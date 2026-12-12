from __future__ import annotations

import argparse
import logging
import os
from pathlib import Path

from campaign_agent.application.services import (
    BriefStrategyService,
    CampaignAnalysisService,
    CampaignDecisionService,
    CampaignRunService,
    EvidenceQueryService,
)
from campaign_agent.infrastructure.brief_strategy import (
    OpenAIBriefNormalizer,
    load_project_env,
)
from campaign_agent.infrastructure.repositories import (
    CsvRequestRepository,
    MarkdownBriefRepository,
    SqliteCampaignDataRepository,
)
from campaign_agent.infrastructure.tracing import JsonlTraceRepository
from campaign_agent.presentation.controller import CampaignController
from campaign_agent.presentation.output import CsvOutputRepository

ROOT=Path(__file__).resolve().parents[1]


def build_controller(requests_path,output_path,dataset,trace_path):
    load_project_env(ROOT.parent)
    enabled=os.getenv("OPENAI_ENABLED","false").lower() in {"1","true","yes"}
    normalizer=None
    if enabled:
        api_key=os.getenv("OPENAI_API_KEY","").strip();model=os.getenv("OPENAI_MODEL","").strip()
        if not api_key or not model:raise ValueError("OPENAI_ENABLED requires OPENAI_API_KEY and OPENAI_MODEL in the project environment")
        normalizer=OpenAIBriefNormalizer(ROOT.parent/".campaign-cache"/"brief-strategies.json",model,api_key)
    request_repo=CsvRequestRepository(requests_path);brief_repo=MarkdownBriefRepository(dataset/"campaign_briefs",normalizer=normalizer);data_repo=SqliteCampaignDataRepository(dataset)
    trace_repo=JsonlTraceRepository(trace_path);csv_repo=CsvOutputRepository(output_path)
    run=CampaignRunService(request_repo,BriefStrategyService(brief_repo),EvidenceQueryService(data_repo),CampaignAnalysisService(),CampaignDecisionService(),csv_repo,trace_repo)
    return CampaignController(run),data_repo,normalizer


def main():
    p=argparse.ArgumentParser(description="Generate auditable Orchestrate campaign recommendations")
    p.add_argument("--requests",type=Path,default=ROOT.parent/"dataset"/"marketing_requests.csv");p.add_argument("--output",type=Path,default=ROOT.parent/"output.csv")
    p.add_argument("--dataset",type=Path,default=ROOT.parent/"dataset");p.add_argument("--trace",type=Path,default=ROOT/"evaluation"/"traces.jsonl")
    a=p.parse_args();logging.basicConfig(level=logging.INFO,format="%(levelname)s %(message)s");controller,repo,normalizer=build_controller(a.requests,a.output,a.dataset,a.trace)
    try:plans=controller.run()
    finally:repo.close()
    logging.info("Generated %d plans: %s",len(plans),a.output)
    if normalizer:logging.info("OpenAI brief normalization usage: calls=%d input_tokens=%d output_tokens=%d model=%s",normalizer.usage["calls"],normalizer.usage["input_tokens"],normalizer.usage["output_tokens"],normalizer.usage["model"])
if __name__=="__main__":main()
