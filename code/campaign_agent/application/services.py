from __future__ import annotations

from collections import defaultdict
from decimal import Decimal, ROUND_DOWN

from campaign_agent.domain.models import (
    CampaignPerformance,
    CampaignPlan,
    CampaignRequest,
    CampaignStrategy,
    EvidenceBundle,
    MetricResult,
)

def _money(value): return value.quantize(Decimal("0.01"),rounding=ROUND_DOWN)

class BriefStrategyService:
    def __init__(self,repository): self.repository=repository
    def for_request(self,request): return self.repository.get_strategy(request)

class EvidenceQueryService:
    def __init__(self,repository): self.repository=repository
    def for_request(self,request): return self.repository.get_evidence(request)

class CampaignAnalysisService:
    def analyze(self,request:CampaignRequest,strategy:CampaignStrategy,evidence:EvidenceBundle)->list[MetricResult]:
        scope_by_id={r["scope_id"]:r for r in evidence.scopes}; eligible={r["scope_id"] for r in evidence.scopes if r["eligible"]}; ads={r["ad_id"]:r for r in evidence.ads}
        outcomes={}
        for report in evidence.outcomes:
            if report["event"]==request.success_event:
                key=report["delivery_id"]
                if key not in outcomes or (report["reported_on"],report["report_id"])>(outcomes[key]["reported_on"],outcomes[key]["report_id"]):outcomes[key]=report
        secondary={}
        for report in evidence.secondary:
            if report["metric"]==request.secondary_metric:
                key=report["delivery_id"]
                if key not in secondary or (report["reported_on"],report["report_id"])>(secondary[key]["reported_on"],secondary[key]["report_id"]):secondary[key]=report
        limits=defaultdict(list)
        for r in evidence.limits: limits[(r["scope_id"],r["ad_id"])].append(r)
        grouped={}
        for d in evidence.deliveries:
            sid,aid=d["scope_id"],d["ad_id"]
            if sid not in eligible or aid not in ads or ads[aid]["campaign_id"]!=request.campaign_id: continue
            g=grouped.setdefault((sid,aid),{"spend":Decimal(0),"outcomes":0,"deliveries":[],"outcome_ids":[],"num":0,"den":0,"secondary_ids":[],"settled":False})
            g["spend"]+=Decimal(str(d["spend_usd"] or 0));g["deliveries"].append(d["delivery_id"])
            o=outcomes.get(d["delivery_id"])
            if o:
                g["outcome_ids"].append(o["report_id"])
                if o["count"] is not None:
                    g["outcomes"]+=int(o["count"])
                    if not o["settles_on"] or o["settles_on"]<=request.as_of:g["settled"]=True
            s=secondary.get(d["delivery_id"])
            if s and s["numerator"] is not None and (not s["settles_on"] or s["settles_on"]<=request.as_of):
                g["num"]+=int(s["numerator"]);g["den"]+=int(s["denominator"]);g["secondary_ids"].append(s["report_id"])
        result=[]
        for (sid,aid),g in sorted(grouped.items()):
            cap=min([Decimal(str(scope_by_id[sid]["max_spend_usd"] or 0))]+[Decimal(str(x["max_spend_usd"])) for x in limits[(sid,aid)] if x["max_spend_usd"] is not None])
            cost=g["spend"]/g["outcomes"] if g["outcomes"] else None
            if strategy.metric_family=="net_contribution":
                value=(request.outcome_value_usd-request.incentive_cost_usd)*g["outcomes"]-g["spend"] if request.outcome_value_usd is not None and g["settled"] else None
                status="confirmed" if g["settled"] and value is not None else "pending" if not g["settled"] else "unavailable"
            elif strategy.metric_family=="outcome_volume":
                value=g["outcomes"] if g["settled"] else None;status="confirmed" if g["settled"] else "pending"
            else:
                value=cost if g["settled"] and cost is not None else None;status="confirmed" if g["settled"] and cost is not None else "pending" if not g["settled"] else "unavailable"
            sec=Decimal(g["num"])*100/g["den"] if g["den"] else None
            meets=None if sec is None else {"<=":sec<=request.secondary_limit_pct,"<":sec<request.secondary_limit_pct,">=":sec>=request.secondary_limit_pct,">":sec>request.secondary_limit_pct,"=":sec==request.secondary_limit_pct}.get(request.secondary_operator)
            ids=sorted(set(g["deliveries"]+g["outcome_ids"]+g["secondary_ids"]+[sid]+[x["limit_id"] for x in limits[(sid,aid)]]))
            result.append(MetricResult(aid,sid,g["spend"],g["outcomes"],value,status,sec,"confirmed" if sec is not None else "pending",meets,max(Decimal(0),cap),ids,g["deliveries"],ads[aid]))
        return result

class CampaignDecisionService:
    def decide(self,request,strategy,evidence,metrics):
        def key(m):
            if m.primary_status!="confirmed" or m.secondary_meets_limit is not True:return (1,Decimal(0),m.scope_id,m.ad_id)
            v=Decimal(m.primary_value)
            return (0,-v if strategy.metric_family=="outcome_volume" else v if strategy.metric_family=="cost_per_outcome" else -v,m.scope_id,m.ad_id)
        ranked=sorted(metrics,key=key)
        for i,m in enumerate(ranked,1):m.rank=i;m.performance_status="winner" if i==1 and key(m)[0]==0 else "eligible" if key(m)[0]==0 else "not_fundable"
        status="insufficient_evidence" if not any(m.primary_status=="confirmed" for m in ranked) else "ranked"
        performance=CampaignPerformance(request.case_id,request.campaign_id,strategy.metric_family,request.as_of,ranked,status,"No candidate has confirmed evidence." if status=="insufficient_evidence" else "Ranked by confirmed strategy-aligned results.")
        remaining=request.budget_usd;allocations=[];funded_scopes=set()
        for m in ranked:
            if m.primary_status!="confirmed" or m.secondary_meets_limit is not True or m.scope_id in funded_scopes:continue
            amount=_money(min(remaining,m.cap_usd))
            if amount<=0:continue
            m.allocation_usd=amount;remaining-=amount;funded_scopes.add(m.scope_id);allocations.append({"ad_variant_id":m.ad_id,"scope":{"scope_id":m.scope_id},"allocation_usd":float(amount)})
            if remaining<=0:break
        dm=[]
        for m in sorted(metrics,key=lambda x:(x.scope_id,x.ad_id)):
            unit="USD" if strategy.metric_family in ("cost_per_outcome","net_contribution") else strategy.outcome_unit
            value=float(m.primary_value) if m.primary_value is not None else None
            dm.append({"ad_variant_id":m.ad_id,"scope":{"scope_id":m.scope_id},"primary":{"name":strategy.primary_metric,"value":value,"unit":unit,"status":m.primary_status},"secondary":{"name":request.secondary_metric,"value":float(m.secondary_value) if m.secondary_value is not None else None,"unit":"percent","status":m.secondary_status,"operator":request.secondary_operator,"limit":float(request.secondary_limit_pct),"meets_limit":m.secondary_meets_limit},"campaign_performance_status":m.performance_status,"rank":m.rank,"confirmed_outcomes":m.outcome_count,"historical_spend_usd":float(m.spend)})
        refs=[]
        for m in ranked:
            for source_id in m.evidence_ids:refs.append({"source_id":source_id,"detail":f"{m.ad_id} / {m.scope_id}: spend ${m.spend:.2f}, {m.outcome_count} outcomes, status {m.primary_status}, rank {m.rank}."})
        creative=[]
        best=next((m for m in ranked if m.performance_status=="winner"),None)
        if best and best.creative:
            creative.append({"ad_variant_id":best.ad_id,"element":"historically best-supported creative","proposed_change":"Continue this ad in the ranked eligible market; test one isolated creative change before attributing a lift.","reference":best.creative.get("media_path") or best.creative.get("ad_copy"),"source_id":best.ad_id})
        grouped=defaultdict(list)
        for t in evidence.tests:grouped[t["comparison_id"]].append(t)
        comparisons=[{"status":"analyzed","comparison_id":cid,"arms":sorted({t["arm_id"] for t in ts}),"varied":sorted({t["changed_element"] for t in ts if t["changed_element"]}),"held_fixed":sorted({x.strip() for t in ts for x in (t["held_fixed"] or "").split(",") if x.strip()}),"finding":"Completed test design available; results for eligible ads are reported in decision metrics."} for cid,ts in sorted(grouped.items())]
        summary=f"Best-supported material: {best.ad_id} in {best.scope_id} with {best.outcome_count} confirmed outcomes and {strategy.primary_metric} {best.primary_value}." if best else "No candidate has enough confirmed evidence to establish a winner."
        brief_context=f" Client brief strategy: {strategy.brief_summary}." if strategy.brief_summary else ""
        rationale=f"Historical {strategy.metric_family} assessment: {summary}{brief_context} Funded {len(allocations)} eligible placement(s); ${remaining:.2f} remains unallocated."
        trace={"performance_status":status,"ranked_candidates":[{"ad_id":m.ad_id,"scope_id":m.scope_id,"rank":m.rank,"status":m.performance_status,"spend":str(m.spend),"outcomes":m.outcome_count,"primary":str(m.primary_value) if m.primary_value is not None else None,"primary_status":m.primary_status,"secondary":str(m.secondary_value) if m.secondary_value is not None else None,"secondary_status":m.secondary_status,"evidence_ids":m.evidence_ids} for m in ranked]}
        return CampaignPlan(request.case_id,allocations,remaining,dm,creative,comparisons,refs,rationale,performance,trace)

class CampaignRunService:
    def __init__(self,requests,briefs,evidence,analyst,decision,output,traces):self.requests=requests;self.briefs=briefs;self.evidence=evidence;self.analyst=analyst;self.decision=decision;self.output=output;self.traces=traces
    def execute(self):
        plans=[];traces=[]
        for request in self.requests.load():
            strategy=self.briefs.for_request(request);bundle=self.evidence.for_request(request);metrics=self.analyst.analyze(request,strategy,bundle);plan=self.decision.decide(request,strategy,bundle,metrics)
            plan.trace.update({"case_id":request.case_id,"campaign_id":request.campaign_id,"as_of":request.as_of,"strategy":strategy.__dict__})
            plans.append(plan);traces.append(plan.trace)
        self.output.write([p.to_output_row() for p in plans]);self.traces.write(traces);return plans
