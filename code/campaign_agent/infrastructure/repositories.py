from __future__ import annotations

import csv
import re
import sqlite3
from dataclasses import replace
from pathlib import Path

from campaign_agent.application.ports import BriefNormalizer
from campaign_agent.application.query_planner import QueryPlanner
from campaign_agent.domain.models import (
    CampaignRequest,
    CampaignStrategy,
    EvidenceBundle,
)

DB_FILES={"scopes":"case_scopes.sqlite","delivery":"delivery_report.sqlite","outcomes":"outcome_reports.sqlite","secondary":"secondary_reports.sqlite","ads":"ads.sqlite","limits":"ad_limits.sqlite","tests":"ab_tests.sqlite","video":"video_segment_metrics.sqlite"}


class CsvRequestRepository:
    REQUIRED={"case_id","campaign_id","as_of","budget_usd","objective","success_event","secondary_metric","secondary_operator","secondary_limit_pct"}
    def __init__(self,path:Path):self.path=path
    def load(self)->list[CampaignRequest]:
        with self.path.open(encoding="utf-8-sig",newline="") as f:
            reader=csv.DictReader(f);missing=self.REQUIRED-set(reader.fieldnames or [])
            if missing:raise ValueError(f"Missing request columns: {sorted(missing)}")
            rows=[CampaignRequest.from_row(r) for r in reader]
        ids=[r.case_id for r in rows]
        if not rows or len(ids)!=len(set(ids)):raise ValueError("Requests are empty or have duplicate case IDs")
        return rows

class MarkdownBriefRepository:
    def __init__(self, directory: Path, normalizer: BriefNormalizer | None = None):
        self.directory = directory
        self.cache = {}
        self.normalizer = normalizer
        self.normalized = {}
    def _get(self,campaign_id):
        if campaign_id in self.cache:return self.cache[campaign_id]
        found=[]
        for path in sorted(self.directory.glob("*.md")):
            text=path.read_text(encoding="utf-8");m=re.search(r"Campaign ID\*\*\s+`([^`]+)`",text)
            if m and m.group(1)==campaign_id:found.append((path,text))
        if len(found)!=1:raise ValueError(f"Expected one brief for {campaign_id}, found {len(found)}")
        self.cache[campaign_id]=found[0];return found[0]
    def get_strategy(self,r:CampaignRequest)->CampaignStrategy:
        path,text=self._get(r.campaign_id);lower=text.lower()
        if r.objective=="net_value":family,metric="net_contribution","net_contribution_per_outcome"
        elif r.objective=="max_confirmed_outcomes":family,metric="outcome_volume","confirmed_outcomes"
        elif r.objective=="cost_per_outcome":family,metric="cost_per_outcome","cost_per_outcome"
        else:raise ValueError(f"Unsupported objective {r.objective} for {r.case_id}")
        unit="household" if "household" in r.success_event else "unit" if "unit" in r.success_event else "order" if "order" in r.success_event else "outcome"
        hours=[int(x) for x in re.findall(r"(\d+) hours?",lower)]
        dedupe="first qualifying outcome per person" if any(x in lower for x in ("count each","count the first","deduplicat","once across the campaign")) else None
        returns="deduct cancellations and returns after settlement" if any(x in lower for x in ("return","cancel","retained")) else "not specified"
        source=path.relative_to(self.directory.parent.parent).as_posix()
        strategy=CampaignStrategy(r.campaign_id,path.stem,family,metric,r.success_event,unit,dedupe,max(hours) if hours else None,returns,any(x in lower for x in ("settled","settle","after the exercise return window")),source,field_sources={"primary_metric":source,"qualifying_event":source})
        if self.normalizer is not None:
            if r.campaign_id not in self.normalized:
                try:
                    self.normalized[r.campaign_id]=self.normalizer.normalize(r.campaign_id,text)
                except (RuntimeError, ValueError) as exc:
                    self.normalized[r.campaign_id]={"status":"needs_review","summary":None,"ambiguities":[str(exc)[:300]],"source_excerpts":[]}
            data=self.normalized[r.campaign_id]
            # The model describes the brief; request fields and calculations remain authoritative.
            strategy=replace(
                strategy,
                extraction_status="openai_structured" if data.get("status")=="extracted" else "needs_review",
                normalizer_provider="OpenAI",
                normalizer_model=self.normalizer.model,
                prompt_schema_version="campaign-brief-v1",
                brief_summary=data.get("summary") if data.get("status")=="extracted" else None,
                ambiguities=data.get("ambiguities",[]),
                source_excerpts=data.get("source_excerpts",[]),
            )
        return strategy

class SqliteCampaignDataRepository:
    def __init__(self,dataset:Path,planner=None):self.dataset=dataset;self.connections={};self.planner=planner or QueryPlanner()
    def _conn(self,name):
        if name not in self.connections:
            uri=(self.dataset/DB_FILES[name]).resolve().as_uri()+"?mode=ro";con=sqlite3.connect(uri,uri=True);con.row_factory=sqlite3.Row;self.connections[name]=con
        return self.connections[name]
    def _query(self,name,sql,params):
        return [dict(row) for row in self._conn(name).execute(sql,params)]
    def get_evidence(self,r:CampaignRequest)->EvidenceBundle:
        scope_query=self.planner.case_scopes(r)
        scopes=self._query("scopes",scope_query.sql,scope_query.parameters);eligible=[s["scope_id"] for s in scopes if s["eligible"]]
        if not eligible:return EvidenceBundle(scopes=scopes)
        ps=",".join("?" for _ in eligible)
        deliveries=self._query("delivery",f"SELECT * FROM delivery_report WHERE scope_id IN ({ps}) AND delivery_date<=? ORDER BY delivery_id",(*eligible,r.as_of))
        adids=sorted({d["ad_id"] for d in deliveries if d["ad_id"]});all_ads=[]
        for i in range(0,len(adids),400):
            batch=adids[i:i+400];p=",".join("?" for _ in batch);all_ads+=self._query("ads",f"SELECT * FROM ads WHERE ad_id IN ({p}) ORDER BY ad_id",tuple(batch))
        ads=[a for a in all_ads if a["campaign_id"]==r.campaign_id];valid={a["ad_id"] for a in ads};deliveries=[d for d in deliveries if d["ad_id"] in valid]
        ids=[d["delivery_id"] for d in deliveries]
        if not ids:return EvidenceBundle(scopes,ads,deliveries)
        p=",".join("?" for _ in ids);cut=r.as_of
        outcomes=self._query("outcomes",f"SELECT * FROM outcome_reports WHERE delivery_id IN ({p}) AND reported_on<=? ORDER BY reported_on,report_id",(*ids,cut))
        secondary=self._query("secondary",f"SELECT * FROM secondary_reports WHERE delivery_id IN ({p}) AND reported_on<=? ORDER BY reported_on,report_id",(*ids,cut))
        limits=self._query("limits",f"SELECT * FROM ad_limits WHERE scope_id IN ({ps}) AND effective_on<=? AND reported_on<=? ORDER BY limit_id",(*eligible,cut,cut))
        tests=self._query("tests",f"SELECT * FROM ab_tests WHERE delivery_id IN ({p}) AND reported_on<=? ORDER BY comparison_id,arm_id",(*ids,cut))
        video=self._query("video",f"SELECT * FROM video_segment_metrics WHERE delivery_id IN ({p}) AND reported_on<=? ORDER BY segment_report_id",(*ids,cut))
        def latest(rows,key_fields):
            out={}
            for row in rows:
                key=tuple(row[x] for x in key_fields)
                if key not in out or (row["reported_on"],row["report_id"])>(out[key]["reported_on"],out[key]["report_id"]):out[key]=row
            return list(out.values())
        return EvidenceBundle(scopes,ads,deliveries,latest(outcomes,("delivery_id","event")),latest(secondary,("delivery_id","metric")),limits,tests,video)
    def close(self):
        for c in self.connections.values():c.close()
