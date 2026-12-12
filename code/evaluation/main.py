"""Independent evaluator entry point; recomputes plans from source repositories."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/"code"))
from campaign_agent.infrastructure.repositories import (
    CsvRequestRepository,
    MarkdownBriefRepository,
    SqliteCampaignDataRepository,
)
from campaign_agent.presentation.output import OUTPUT_FIELDS

CHECKS=("scope_eligibility","as_of_cutoff","metric_correctness_and_status","citation_integrity","budget_caps_secondary","csv_contract_coverage")
def result(status,reason,observed=None):return {"status":status,"reason":reason,"observed":observed}

def independently_recompute(req,strategy,evidence):
    """Separate evaluator implementation: derive results from source rows, not agent metrics."""
    deliveries={(d["delivery_id"]):(d["scope_id"],d["ad_id"]) for d in evidence.deliveries}
    outcome_by_delivery={}
    for row in evidence.outcomes:
        if row["event"]!=req.success_event:continue
        old=outcome_by_delivery.get(row["delivery_id"])
        if old is None or (row["reported_on"],row["report_id"])>(old["reported_on"],old["report_id"]):outcome_by_delivery[row["delivery_id"]]=row
    secondary_by_delivery={}
    for row in evidence.secondary:
        if row["metric"]!=req.secondary_metric:continue
        old=secondary_by_delivery.get(row["delivery_id"])
        if old is None or (row["reported_on"],row["report_id"])>(old["reported_on"],old["report_id"]):secondary_by_delivery[row["delivery_id"]]=row
    sums=defaultdict(lambda:{"spend":Decimal(0),"outcomes":0,"settled":False,"numerator":0,"denominator":0})
    for d in evidence.deliveries:
        key=(d["scope_id"],d["ad_id"]);acc=sums[key];acc["spend"]+=Decimal(str(d["spend_usd"] or 0))
        out=outcome_by_delivery.get(d["delivery_id"])
        if out and out["count"] is not None:
            acc["outcomes"]+=int(out["count"])
            if not out["settles_on"] or out["settles_on"]<=req.as_of:acc["settled"]=True
        sec=secondary_by_delivery.get(d["delivery_id"])
        if sec and sec["numerator"] is not None and (not sec["settles_on"] or sec["settles_on"]<=req.as_of):
            acc["numerator"]+=int(sec["numerator"]);acc["denominator"]+=int(sec["denominator"] or 0)
    output={}
    for key,acc in sums.items():
        spend=acc["spend"];outcomes=acc["outcomes"]
        if strategy.metric_family=="cost_per_outcome":
            value=spend/outcomes if acc["settled"] and outcomes else None
            status="confirmed" if value is not None else "unavailable" if acc["settled"] else "pending"
        elif strategy.metric_family=="outcome_volume":
            value=outcomes if acc["settled"] else None;status="confirmed" if acc["settled"] else "pending"
        else:
            value=(req.outcome_value_usd-req.incentive_cost_usd)*outcomes-spend if req.outcome_value_usd is not None and acc["settled"] else None
            status="confirmed" if value is not None else "pending" if not acc["settled"] else "unavailable"
        sec=Decimal(acc["numerator"])*100/acc["denominator"] if acc["denominator"] else None
        meets=None if sec is None else {"<=":sec<=req.secondary_limit_pct,"<":sec<req.secondary_limit_pct,">=":sec>=req.secondary_limit_pct,">":sec>req.secondary_limit_pct,"=":sec==req.secondary_limit_pct}.get(req.secondary_operator)
        output[key]={"primary_value":value,"primary_status":status,"secondary_value":sec,"secondary_status":"confirmed" if sec is not None else "pending","secondary_meets_limit":meets,"outcome_count":outcomes}
    return output

def evaluate_case(req,row,briefs,repo,shape_error=None):
    strategy=briefs.get_strategy(req);e=repo.get_evidence(req);metrics=independently_recompute(req,strategy,e)
    scopes={x["scope_id"]:x for x in e.scopes};ads={x["ad_id"]:x for x in e.ads};eligible={(d["scope_id"],d["ad_id"]) for d in e.deliveries}
    checks={}
    try:
        arr={k:json.loads(row[k]) for k in ("allocations_json","decision_metrics_json","creative_recommendations_json","comparisons_json","evidence_refs_json")}
        for k,v in arr.items():
            if not isinstance(v,list) or any(not isinstance(x,dict) for x in v):raise ValueError(f"{k} must be array of objects")
        alloc=arr["allocations_json"];dm=arr["decision_metrics_json"];refs=arr["evidence_refs_json"]
    except (KeyError,ValueError,json.JSONDecodeError) as ex:
        alloc=[];dm=[];refs=[];shape_error=shape_error or str(ex)
    bad=[]
    for a in alloc:
        sid=(a.get("scope") or {}).get("scope_id");aid=a.get("ad_variant_id")
        if sid not in scopes or not scopes[sid]["eligible"] or (sid,aid) not in eligible or ads.get(aid,{}).get("campaign_id")!=req.campaign_id:bad.append({"scope_id":sid,"ad_id":aid})
    checks["scope_eligibility"]=result("fail" if bad else "pass","Every funded ad/scope is in this case and eligible." if not bad else "Unknown or ineligible allocation.",bad)
    post=[]
    for group in (e.deliveries,e.outcomes,e.secondary,e.limits,e.tests,e.video):
        for x in group:
            for k in ("delivery_date","reported_on","effective_on"):
                if x.get(k) and x[k]>req.as_of:post.append(x.get("delivery_id") or x.get("report_id") or x.get("limit_id") or x.get("comparison_id"))
    checks["as_of_cutoff"]=result("fail" if post else "pass","Source queries enforce delivery/publication/effective cutoff." if not post else "Post-cutoff evidence returned.",sorted(set(post)))
    expected=metrics;metric_errors=[]
    if len(dm)!=len(expected):metric_errors.append(f"Expected {len(expected)} metric candidates, got {len(dm)}")
    for d in dm:
        key=((d.get("scope") or {}).get("scope_id"),d.get("ad_variant_id"));m=expected.get(key)
        if m is None:metric_errors.append(f"Unknown metric candidate {key}");continue
        p=d.get("primary") or {};s=d.get("secondary") or {}
        expected_value=float(m["primary_value"]) if m["primary_value"] is not None else None
        if p.get("value")!=expected_value or p.get("status")!=m["primary_status"]:metric_errors.append({"candidate":key,"primary_expected":[expected_value,m["primary_status"]],"primary_observed":[p.get("value"),p.get("status")]})
        sec=float(m["secondary_value"]) if m["secondary_value"] is not None else None
        if s.get("value")!=sec or s.get("status")!=m["secondary_status"] or s.get("meets_limit")!=m["secondary_meets_limit"]:metric_errors.append({"candidate":key,"secondary_mismatch":True})
    checks["metric_correctness_and_status"]=result("fail" if metric_errors else "pass","Recomputed candidate metrics from source outcomes, spend, denominators, and settled windows." if not metric_errors else "Reported metrics/status differ from source recomputation.",metric_errors)
    ids={x["scope_id"] for x in e.scopes}|{x["ad_id"] for x in e.ads}|{x["delivery_id"] for x in e.deliveries}|{x["report_id"] for x in e.outcomes+e.secondary}|{x["limit_id"] for x in e.limits}|{x["comparison_id"] for x in e.tests}|{x["segment_report_id"] for x in e.video}|{req.case_id,req.campaign_id}
    badrefs=[x.get("source_id") for x in refs if x.get("source_id") not in ids]
    checks["citation_integrity"]=result("fail" if badrefs else "pass","All references resolve to this case's source evidence." if not badrefs else "Some cited source IDs are missing or outside the case.",badrefs)
    budget_error=[];allocated=Decimal(0);pair_alloc={}
    for a in alloc:
        amount=Decimal(str(a.get("allocation_usd",0)));allocated+=amount;key=((a.get("scope") or {}).get("scope_id"),a.get("ad_variant_id"));pair_alloc[key]=pair_alloc.get(key,Decimal(0))+amount
    unallocated=Decimal(str(row.get("unallocated_budget_usd",0) or 0)) if row else Decimal(0)
    if abs(allocated+unallocated-req.budget_usd)>Decimal("0.011"):budget_error.append({"budget":str(req.budget_usd),"allocated":str(allocated),"unallocated":str(unallocated)})
    caps={}
    for sid,scope in scopes.items():
        for _,aid in [x for x in eligible if x[0]==sid]:
            values=[Decimal(str(scope["max_spend_usd"] or 0))]+[Decimal(str(x["max_spend_usd"])) for x in e.limits if x["scope_id"]==sid and x["ad_id"]==aid and x["max_spend_usd"] is not None]
            caps[(sid,aid)]=min(values)
    for key,value in pair_alloc.items():
        if key in caps and value>caps[key]:budget_error.append({"cap":key,"allowed":str(caps[key]),"allocated":str(value)})
        m=expected.get(key)
        if m and (m["primary_status"]!="confirmed" or m["secondary_meets_limit"] is not True):budget_error.append({"unsupported_or_guardrail":key,"primary_status":m["primary_status"],"secondary":m["secondary_meets_limit"]})
    checks["budget_caps_secondary"]=result("fail" if budget_error else "pass","Budget reconciles; caps and primary/secondary funding guardrails pass." if not budget_error else "Budget, cap, or evidence/secondary guardrail failed.",budget_error)
    checks["csv_contract_coverage"]=result("fail" if shape_error else "pass",shape_error or "Output row and JSON arrays match the row contract.",shape_error)
    statuses=[x["status"] for x in checks.values()];verdict="fail" if "fail" in statuses else "needs_review" if "unverifiable" in statuses else "pass"
    return {"case_id":req.case_id,"verdict":verdict,"checks":checks}

def run(request_path,output_path,dataset,report_path):
    requests=CsvRequestRepository(request_path).load()
    try:
        with output_path.open(encoding="utf-8-sig",newline="") as f:reader=csv.DictReader(f);fields=reader.fieldnames or [];rows=list(reader)
        header_error=None if fields==OUTPUT_FIELDS else f"Header mismatch: {fields}"
    except Exception as ex:fields=[];rows=[];header_error=f"Cannot read output: {ex}"
    by={};counts=Counter()
    for r in rows:counts[r.get("case_id")]+=1;by.setdefault(r.get("case_id"),r)
    report=[];repo=SqliteCampaignDataRepository(dataset);briefs=MarkdownBriefRepository(dataset/"campaign_briefs")
    try:
        for req in requests:
            err=header_error or (f"Missing {req.case_id}" if req.case_id not in by else f"Duplicate {req.case_id}" if counts[req.case_id]!=1 else None)
            report.append(evaluate_case(req,by.get(req.case_id,{}),briefs,repo,err))
    finally:repo.close()
    expected={x.case_id for x in requests};actual=set(by);aggregate={"cases":len(requests),"missing":sorted(expected-actual),"extra":sorted(actual-expected),"duplicates":{k:v for k,v in counts.items() if v>1},"header":fields}
    totals=Counter(x["verdict"] for x in report);check_totals={name:Counter(x["checks"][name]["status"] for x in report) for name in CHECKS}
    report_path.parent.mkdir(parents=True,exist_ok=True)
    with report_path.open("w",encoding="utf-8",newline="\n") as f:
        f.write(f"# Independent evaluation\n\nCases: {len(report)}; pass: {totals['pass']}; fail: {totals['fail']}; needs review: {totals['needs_review']}\n\n")
        f.write("## Check summary\n\n| Check | Pass | Fail | Unverifiable |\n|---|---:|---:|---:|\n")
        for name,counts_ in check_totals.items():f.write(f"| {name} | {counts_['pass']} | {counts_['fail']} | {counts_['unverifiable']} |\n")
        f.write(f"\n## Coverage\n\n```json\n{json.dumps(aggregate,indent=2)}\n```\n\n## Per-case verdicts\n")
        for item in report:
            f.write(f"\n### {item['case_id']}: {item['verdict']}\n")
            for name,c in item["checks"].items():
                f.write(f"- **{name}: {c['status']}** — {c['reason']}\n")
                if c.get("observed") not in (None,[],{}):f.write(f"  - Details: `{json.dumps(c['observed'],ensure_ascii=False,default=str)}`\n")
    return report,aggregate

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--requests",type=Path,default=ROOT/"dataset/marketing_requests.csv");p.add_argument("--output",type=Path,default=ROOT/"output.csv");p.add_argument("--dataset",type=Path,default=ROOT/"dataset");p.add_argument("--report",type=Path,default=ROOT/"code/evaluation/evaluation.md");a=p.parse_args()
    report,agg=run(a.requests,a.output,a.dataset,a.report);print(json.dumps({"cases":len(report),"verdicts":dict(Counter(x['verdict'] for x in report)),"coverage":agg,"report":str(a.report)}))
if __name__=="__main__":main()
