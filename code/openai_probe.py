"""Make one isolated OpenAI brief-normalization request and print its result."""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
from pathlib import Path

from campaign_agent.infrastructure.brief_strategy import (
    OpenAIBriefNormalizer,
    load_project_env,
)


CODE_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = CODE_ROOT.parent
DATASET_ROOT = PROJECT_ROOT / "dataset"


def _campaign_ids(requests_path: Path) -> list[str]:
    with requests_path.open(encoding="utf-8-sig", newline="") as source:
        return sorted({row["campaign_id"] for row in csv.DictReader(source) if row.get("campaign_id")})


def _find_brief(campaign_id: str) -> str:
    matches = []
    for path in sorted((DATASET_ROOT / "campaign_briefs").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        match = re.search(r"Campaign ID\*\*\s+`([^`]+)`", text)
        if match and match.group(1) == campaign_id:
            matches.append(text)
    if len(matches) != 1:
        raise ValueError(f"Expected one brief for {campaign_id}, found {len(matches)}")
    return matches[0]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign-id", help="Campaign to probe; defaults to the first campaign in marketing_requests.csv")
    parser.add_argument("--model", help="Optional model override for this probe; does not edit .env")
    args = parser.parse_args()

    load_project_env(PROJECT_ROOT)
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    model = args.model or os.getenv("OPENAI_MODEL", "").strip()
    if not api_key or not model:
        parser.error("Set OPENAI_API_KEY and OPENAI_MODEL in the repository-root .env")

    campaigns = _campaign_ids(DATASET_ROOT / "marketing_requests.csv")
    campaign_id = args.campaign_id or (campaigns[0] if campaigns else None)
    if not campaign_id or campaign_id not in campaigns:
        parser.error("Campaign ID is not present in marketing_requests.csv")

    normalizer = OpenAIBriefNormalizer(
        cache_path=PROJECT_ROOT / ".campaign-cache" / "brief-strategies.json",
        model=model,
        api_key=api_key,
    )
    try:
        result = normalizer.normalize(
            campaign_id,
            _find_brief(campaign_id),
            use_cache=False,
            cache_response=False,
        )
    except RuntimeError as exc:
        status = normalizer.last_http_status
        print(f"OpenAI request failed; HTTP status: {status if status is not None else 'no response'}")
        print(str(exc))
        return 1

    print(f"OpenAI response: HTTP {normalizer.last_http_status}")
    print(f"Model: {model}; input tokens: {normalizer.usage['input_tokens']}; output tokens: {normalizer.usage['output_tokens']}")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if normalizer.last_http_status == 200 else 1


if __name__ == "__main__":
    raise SystemExit(main())
