# Campaign analysis agent

Python solution for the HackerRank Orchestrate December 2026 campaign allocation challenge.

The submission archive also includes the project-level `AGENTS.md`, analyst skill, capability map, problem statement, agent trace instructions, and functional/technical specifications. These explain the design constraints and intended behavior. The supplied dataset and generated root `output.csv` remain separate from `code.zip`.

## Architecture

`main.py` is the stable CLI. `campaign_agent/bootstrap.py` composes the controller, application services, and injected adapters. Domain models contain no SQLite or file-system logic. Repository implementations read request CSV/briefs and read-only SQLite data. Services analyze metrics and decide allocations. The independent evaluator re-reads source data.

## Run the agent and evaluator

Python 3.12+; baseline uses only the standard library. Install Python 3.12 from the official Python distribution if it is not already available.

Run these commands from the repository root, in order:

```powershell
python code/main.py
python code/evaluation/main.py
```

`python code/main.py` reads every request in `dataset/marketing_requests.csv`, joins it to the matching campaign brief, queries the SQLite evidence, calculates and ranks eligible ad/market options, and generates `output.csv` in the repository root. It also writes one decision trace per case to `code/evaluation/traces.jsonl`.

`python code/evaluation/main.py` reads the generated `output.csv` and independently re-queries the source files. It checks case and market eligibility, the `as_of` cutoff, metrics and pending/confirmed status, evidence citations, budget and secondary limits, and CSV structure. It writes the per-case results to `code/evaluation/evaluation.md`.

Paths can be overridden with `--requests`, `--dataset`, `--output`, `--trace`, and evaluator `--report` options. Source CSV and SQLite files are read-only.

To test OpenAI separately without changing `output.csv`, evaluation results, the batch trace, or the successful-response cache, run one real brief request:

```powershell
python code/openai_probe.py
python code/openai_probe.py --campaign-id campaign_18
python code/openai_probe.py --campaign-id campaign_18 --model gpt-6.1-terra
```

Each probe bypasses cache and makes at most one API call, so each retry may incur a charge if the provider processes it. It prints the HTTP status and, on HTTP 200, the validated JSON plus token counts. Network failures are reported as `no response`; HTTP errors show their status code. Choose a campaign ID present in `dataset/marketing_requests.csv`. `--model` overrides the configured model for that probe only and leaves `.env` unchanged.

## Strategy and analysis

The campaign brief is normalized into a typed `CampaignStrategy`. Strategy families include cost per confirmed outcome, net contribution, and confirmed outcome volume. The analyst applies the request's qualifying event, cutoff, and secondary metric, distinguishes pending from confirmed results, and ranks eligible ad/scope candidates. The decision service funds confirmed candidates whose secondary limit is confirmed and met, subject to case/ad spend caps. Unsubstantiated budget remains unallocated.

OpenAI Structured Outputs optionally extracts stable strategy rules and a short summary from each campaign brief. It does not calculate metrics, choose ads, or allocate budgets. Python validates and uses request fields and source records as the authority. To enable it, configure `OPENAI_ENABLED=true`, `OPENAI_API_KEY`, and `OPENAI_MODEL` in the repository-root `.env`; keep the real `.env` out of version control and submission archives. The adapter sends only the campaign ID and matching brief, sets `store=false`, requires strict JSON Schema output, verifies every cited excerpt is an exact brief substring, and caches responses in the ignored `.campaign-cache/` directory. On API or validation failure, the deterministic parser continues with `needs_review` in the trace.

The model response is a JSON object with bounded fields: `campaign_id` (string, 1–80 chars), `summary` (nullable string, max 600), strategy rule strings (nullable, max 300), `outcome_unit` (nullable string, max 80), `attribution_window_hours` (nullable integer, 1–8760), `settlement_required` (boolean), `status` (enum), `ambiguities` (up to 8 strings, max 300 each), and `source_excerpts` (up to 8 exact brief excerpts, max 240 chars each). The canonical strict schema and prompt are `prompts/brief_strategy.schema.json` and `prompts/brief_strategy_normalizer.md`; the adapter reads these files directly.

## Evaluator

The evaluator independently loads each request, brief, case scope, ad, delivery, and report. It has a separate metric-recalculation implementation and does not trust the agent's metric outputs. It checks case/scope/ad eligibility, `as_of`, metric values/statuses, citation resolution, budget/caps/secondary guardrails, and exact CSV header/coverage/JSON array shape. It writes one verdict per scored case.

## Results dashboard

Open `evaluation/metrics_dashboard.html` in a browser for an interactive English-language view of the scored run. It summarizes the 500 requests, budget allocations, objective categories, and case-level performance. The top ten ranks recommended placements by allocation amount; it does not compare campaign performance across different client objectives.

The **OpenAI structured outputs** section contains the normalized brief fields returned by the model for each of the 30 campaigns, including summary, primary metric, qualifying outcome, attribution and settlement rules, ambiguities, and exact source excerpts. Open a campaign card to inspect its fields. OpenAI interpreted briefs; Python calculated metrics and allocations from source data. The dashboard is for review and presentation and does not affect the agent run.

## Reproduction and limitations

Run the agent, then the evaluator using the commands above. The evaluator makes no model calls. When OpenAI normalization is enabled, the agent logs actual API call and token counts; report the observed values, not estimates. The implementation does not claim causal creative lift from observational data. It uses completed comparison designs as context and ranks evidence at ad/scope grain. Review all evaluator failures and any `needs_review` outcomes before submission.
