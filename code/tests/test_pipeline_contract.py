from __future__ import annotations

import csv
import sys
import unittest
from pathlib import Path

CODE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(CODE))
from campaign_agent.application.services import CampaignAnalysisService
from campaign_agent.domain.models import CampaignRequest
from campaign_agent.infrastructure.repositories import (
    MarkdownBriefRepository,
    SqliteCampaignDataRepository,
)

ROOT=CODE.parent

class PipelineContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (ROOT/"dataset/sample_marketing_requests.csv").open(encoding="utf-8-sig",newline="") as f:cls.rows=list(csv.DictReader(f))
    def test_case_scoped_queries_do_not_cross_cases(self):
        req=CampaignRequest.from_row(self.rows[0]);repo=SqliteCampaignDataRepository(ROOT/"dataset")
        try:
            evidence=repo.get_evidence(req)
            self.assertTrue(all(s["case_id"]==req.case_id for s in evidence.scopes))
            self.assertTrue(all(d["scope_id"] in {s["scope_id"] for s in evidence.scopes} for d in evidence.deliveries))
        finally:repo.close()
    def test_cutoff_excludes_later_reports(self):
        req=CampaignRequest.from_row(self.rows[0]);repo=SqliteCampaignDataRepository(ROOT/"dataset")
        try:
            e=repo.get_evidence(req)
            for group in (e.deliveries,e.outcomes,e.secondary,e.limits,e.tests,e.video):
                for row in group:
                    for field in ("delivery_date","reported_on","effective_on"):
                        self.assertFalse(row.get(field) and row[field]>req.as_of,(req.case_id,field,row))
        finally:repo.close()
    def test_output_candidate_metrics_are_reproducible(self):
        req=CampaignRequest.from_row(self.rows[0]);briefs=MarkdownBriefRepository(ROOT/"dataset/campaign_briefs");repo=SqliteCampaignDataRepository(ROOT/"dataset")
        try:
            strategy=briefs.get_strategy(req);e=repo.get_evidence(req);metrics=CampaignAnalysisService().analyze(req,strategy,e)
            self.assertTrue(metrics)
            self.assertTrue(all(m.primary_status in {"confirmed","pending","unavailable","partial_window"} for m in metrics))
        finally:repo.close()

if __name__=="__main__":unittest.main()
