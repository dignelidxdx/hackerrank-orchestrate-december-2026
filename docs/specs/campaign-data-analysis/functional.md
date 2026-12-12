# Functional Specification: Campaign Data Analysis Agent

## Status

Approved for implementation by the participant on 2026-12-12.

## Current and target code structure

The current repository structure is:

```text
code/
  main.py                  # current solution entry point; currently a starter/empty file
  evaluation/
    main.py                # current evaluator entry point; currently a starter/empty file
    evaluation.md          # generated per-case verdict report
    usage_report.md        # full-run usage and cost report
```

The implemented structure is:

```text
code/
  main.py                  # stable CLI entry point
  openai_probe.py          # one-brief API diagnostic; does not run the scored batch
  README.md                # setup, configuration, run, and evaluation instructions
  .env.example             # optional runtime setting names; no credentials
  prompts/
    brief_strategy_normalizer.md # canonical extraction prompt
    brief_strategy.schema.json   # canonical strict response schema
  campaign_agent/
    domain/
      models.py             # Request, CampaignStrategy, EvidenceBundle, MetricResult, Plan contracts
    application/
      ports.py              # repository and optional brief-normalizer interfaces
      services.py           # analysis, decision, and run orchestration
      query_planner.py      # named case-scope query and bound parameters
    infrastructure/
      repositories.py       # CSV/brief readers and read-only SQLite evidence repository
      brief_strategy.py     # optional OpenAI adapter and deterministic prompt/schema validation
      tracing.py            # per-case JSONL decision traces
    presentation/
      controller.py         # delegates execution to the run service
      output.py             # exact CSV serialization and JSON-cell validation
    bootstrap.py             # composition root; dependency injection and runtime configuration
  evaluation/
    main.py                # independent evaluator CLI; re-queries and recomputes checks
    evaluation.md          # generated one-verdict-per-case report for the scored run
    usage_report.md        # generated actual model/token/cost report
  tests/
    test_pipeline_contract.py # query isolation, cutoff, and metric contract checks
```

The kickoff files remain in `dataset/` and are read-only. The generated `output.csv` is written at the repository root and submitted separately. `.env` is local-only, ignored by Git, and excluded from archives. OpenAI normalization is an optional adapter; the baseline runs without it.

The Python flow uses inversion of control: the controller does not construct SQLite connections or business services directly. `bootstrap.py` supplies concrete repositories and optional normalizer implementations to application services through constructor injection. Services depend on abstract repository ports, allowing test doubles or alternate CSV/SQLite implementations without changing decision rules. The repository layer connects CSV/brief/media sources and the eight SQLite files as read-only data stores; domain code sees typed records rather than raw SQL rows.

## Objective

Build a reproducible agent that processes each campaign request using the supplied briefs, SQLite reports, creative catalog, and media evidence. It recommends eligible ad placements and budget allocations, explains the decision using traceable evidence, and emits the challenge's required `output.csv`. A separate evaluator independently checks whether retrieval, calculations, recommendations, citations, and output are supported by source data.

## Users and stakeholders

- Marketing analyst: needs a defensible allocation recommendation for each client request.
- Challenge evaluator: needs machine-readable plans and evidence-supported decisions for all 500 scored cases.
- Solution maintainer: needs deterministic, inspectable processing and clear diagnostics when inputs or evidence are incomplete.

## Scope

- Process scored and sample requests by `case_id`, using `campaign_id`, `scope_id`, and `as_of` as retrieval context.
- Retrieve campaign briefs; eligible scopes; ads and creative metadata; deliveries; primary outcomes; secondary metrics; ad and scope limits; completed A/B tests; and relevant video segment metrics.
- Calculate primary and secondary metrics from source counts, identify pending or unavailable measurements, and preserve evidence identifiers.
- Convert each campaign brief into a typed strategy object describing the metric family, qualifying outcome, deduplication/attribution rules, measurement windows, return/cancellation treatment, secondary limits, and budget constraints.
- Recommend supported allocations, creative changes, completed comparison findings, or feasible future tests.
- Generate the exact required CSV schema and one evaluator verdict per scored case.

## Non-goals

- No live ad buying, campaign mutation, publishing, or interaction with external advertising systems.
- No training a predictive model or inventing forecasts where the evidence does not support them.
- No distributed streaming platform, Kafka, cloud warehouse, vector database, or service deployment for this fixed local batch unless a measured requirement later justifies one.
- No treating competitor data as directly comparable without matching objective, audience, and measurement window.

## Functional capabilities

1. **Request intake and query selection:** parse each `marketing_requests.csv` row, validate required identifiers, budget, objective, metric rules, cutoff, and optional test fields, then select the appropriate query templates and analysis paths from those request values.
2. **Python query execution:** use Python's SQLite adapter to run parameterized, case-scoped SQL against the relevant databases. Retrieve the campaign brief and only sources relevant to the case and eligible scopes. Apply the cutoff according to each source's event and publication semantics.
3. **Creative inspection:** retrieve copy, CTA, media paths, and relevant image/video observations only when they can affect the recommendation. Cite precise text, image detail, or original-video timestamps when used.
4. **Metric calculation:** join deliveries to outcome and secondary reports by documented identifiers; calculate rates and cost metrics from counts and denominators; distinguish `confirmed`, `pending`, `unavailable`, `partial_window`, and `projected` status.
5. **Comparison analysis:** use completed A/B evidence available by the cutoff, report both primary and secondary outcomes, and attribute creative effects only to isolated changes. Propose a future test when more evidence could change the plan; state arms, varied and fixed factors, decision rule, estimated costs, and timing when specified.
6. **Client-specific decision:** combine the typed client strategy, calculated evidence, eligible ads/scopes, and request budget. Recommend only eligible combinations, honor spend caps and client metric limits, allocate only evidence-supported amounts, and reconcile allocations with unallocated budget.
7. **Output and trace generation:** emit one row per request in the exact challenge column order; serialize each JSON field as the contract requires; record per-case source IDs, filters, calculations, decision steps, and validation results.
8. **Independent evaluation:** re-query source records and recompute metrics and constraints rather than trusting agent assertions. Run the mandatory checks listed below and produce one verdict with reasons and relevant evidence per scored `case_id`.

The agent does not ask an LLM to invent executable SQL. Python selects reviewed SQL templates from validated request fields, binds the row's IDs and cutoff as parameters, and returns typed evidence to deterministic metric and planning functions.

The strategy catalog normalizes recurring brief patterns into explicit types, including cost-per-outcome, net contribution after returns/ad spend, volume/unit maximization, deduplicated outcomes, attributed funnel outcomes with elapsed windows, and zero-outcome ratio-unavailable behavior. The brief remains the source of truth; a normalized object must retain its source brief and extraction confidence/status, and ambiguous rules require review instead of being silently guessed.

### Optional OpenAI brief-normalization support

An OpenAI API client may assist only when deterministic parsing and known strategy rules cannot confidently map a campaign brief into the typed strategy object. Python sends the relevant brief text and a versioned schema/prompt, requests structured output, and validates every field locally against the schema and source text. The result includes field-level source excerpts or references and a `verified`/`needs_review` status.

The API is optional. Without credentials, on API failure, or when output fails validation, the system uses deterministic parsing for known patterns and marks unresolved fields `needs_review`; it must not silently guess. OpenAI does not generate or execute SQL, calculate campaign metrics, determine eligibility, set allocations, or override budget and secondary-metric constraints. All numeric analysis and final plan invariants remain local and deterministic.

Record provider, model identifier, prompt/schema version, call count, input/output token counts, and estimated cost when returned or reliably measured. Never fabricate usage or cost. Keep credentials in environment variables, exclude them from logs and archives, and do not send source databases, user credentials, or unrelated campaign data to the API. Cache normalized results by brief content hash and schema/prompt version so repeated runs avoid duplicate calls. If provider retention/privacy settings cannot be established, do not send the brief until reviewed.

## Business rules

- `as_of` is the historical evidence cutoff. Evidence published after it cannot support today's allocation.
- Eligibility is determined by the request's case scope, campaign, market, audience, channel, ad, and applicable caps.
- A missing or unsettled report is not a measured zero. Use `null` or a pending/unavailable status as specified by the output contract.
- Primary outcome evidence determines support for the client's objective; secondary evidence enforces the stated limit.
- All allocations must be nonnegative, eligible, within per-scope/ad caps, and sum to no more than the request budget. Unallocated budget equals request budget minus rollout allocations.
- Test budget estimates are separate from rollout allocations. Only include test cost and timing claims when inputs support them.
- Evidence references identify actual source records and the claim each record supports.

## Independent evaluator requirements

The evaluator processes each scored request and the agent's output and trace. It must independently read the relevant source databases and return a per-case verdict with individual check statuses, reasons, and source identifiers. It must not treat the agent's own metric values or trace conclusions as ground truth.

| Check | Required validation | Failure examples |
|---|---|---|
| Request and eligibility scope | Confirm every query/trace row and every allocation is linked to the request's `case_id`; resolve `scope_id`; verify market, audience, channel, ad, and campaign are allowed by the matching case scopes and briefs | Evidence from another case; peer ad funded as client ad; ineligible market or placement |
| Historical cutoff | Independently inspect relevant event/delivery dates, publication dates, and measurement-window status; reject evidence unavailable by `as_of` for the decision | Later-published outcome or post-cutoff delivery used as historical support |
| Metric correctness and status | Recompute spend, qualifying outcomes, rates, and cost per result from source counts and compatible windows; compare values and denominators; preserve pending/unavailable distinctly from confirmed zero | Wrong join/double count; averaging rates with different denominators; treating pending as zero or zero outcomes as zero cost |
| Citation integrity | Resolve every `evidence_refs_json.source_id` to a real source row or creative asset; confirm it belongs to the case/cutoff and supports the associated claim | Missing ID; unrelated record; citation exists but does not support the stated result |
| Plan constraints | Reconcile allocations and unallocated budget to request budget; check nonnegative values, per-ad/per-scope caps, eligibility, and secondary metric operator/limit using independent metric results | Budget overrun; cap exceeded; failing secondary metric funded without justified handling |
| CSV contract and coverage | Parse CSV with a real CSV parser; compare exact header/order and scored `case_id` multiset; validate required cells and each JSON cell as an array of objects with required field types/statuses | Missing/duplicate/extra case; malformed quoting/JSON; wrong columns or semantics |

Each check returns `pass`, `fail`, or `not_applicable` only when justified; missing source data or unverifiable claims should be reported as `needs_review`/`unverifiable`, not silently passed. The case verdict is `pass` only when all applicable required checks pass. Aggregate reporting includes counts by verdict and check, plus actionable reasons; it does not hide per-case failures in averages.

## Output contract and field meanings

The agent writes exactly one CSV record per scored request, preserving this exact header order:

```text
case_id,allocations_json,unallocated_budget_usd,decision_metrics_json,creative_recommendations_json,comparisons_json,evidence_refs_json,rationale
```

| Field | Purpose and expected content |
|---|---|
| `case_id` | Identifies the request row being answered; must match exactly one scored input case. |
| `allocations_json` | JSON array of funded ad/scope placements and USD amounts. Every item must be eligible and within caps. Empty array when no spend is supported. |
| `unallocated_budget_usd` | Request budget remaining after rollout allocations. Test proposals do not reduce this value. |
| `decision_metrics_json` | JSON array of primary and secondary metric results for options that informed the decision, including values, units, statuses, secondary operator/limit, and whether the limit is met. |
| `creative_recommendations_json` | JSON array of keep/edit/new-creative recommendations. Include the exact copy, image detail, or original-video timestamp and source when it matters. |
| `comparisons_json` | JSON array of completed A/B findings or proposed future tests, including arms, changed and held-fixed factors, decision rule, and cost/timing feasibility when the request provides those inputs. |
| `evidence_refs_json` | JSON array mapping real source IDs to the specific facts or claims they support. |
| `rationale` | Concise human-readable explanation tying objective, evidence, constraints, allocation, and unallocated funds together. |

All `_json` columns are single-line JSON arrays of objects. Use `null` for pending/undefined values and numeric `0` only for measured zero. Detailed schemas follow `dataset/output_json.md`.

## Historical campaign success and performance objective

The system must answer two questions for every request:

1. **Did the existing campaign perform against this client's success strategy?** Calculate historical confirmed qualifying outcomes and the brief-defined metric (for example retained sales, cost per outcome, net contribution, or eligible unit volume) from settled cohorts available by `as_of`. Say whether the result meets a client target/guardrail when one exists; otherwise report the measured result without inventing a target.
2. **Which proven campaign material should receive remaining budget?** Rank eligible ad/creative × market/scope combinations by their evidence for the same success strategy, subject to secondary limits, caps, and uncertainty. Do not transfer credit from clicks to sales, attribute lift to a creative element not isolated by a comparison, or imply future spend guarantees future outcomes.

The internal `CampaignPerformance` record is keyed by `case_id` and `campaign_id`. It stores objective/strategy family, `as_of`, comparison window, ad ID, creative/media reference, scope/market dimensions, spend, confirmed outcomes and unit, primary metric/value/status, secondary metric/value/status/limit check, evidence source IDs, rank/recommendation status, and uncertainty/reason. Multiple candidates may tie or remain incomparable; retain that status instead of forcing a winner.

Allocation policy may select at most one ad per scope in the baseline unless a request explicitly calls for a multi-ad comparison/test or campaign evidence and brief rules justify splitting that market. The 37 worked examples include two cases that split a scope across ads; those are known reference-policy exceptions that require case evidence and strategy review before broadening the default.

The published CSV header is fixed. Surface this information through `decision_metrics_json`, `creative_recommendations_json`, `evidence_refs_json`, and `rationale`; do not add output columns. If no candidate has confirmed comparable outcomes, report `insufficient_evidence`, leave unsupported funds unallocated, and explain what evidence is missing.

## Acceptance criteria

- The agent processes every input request once and produces exactly one matching `case_id` row.
- Output header and field order exactly match `problem_statement.md`; all `_json` fields parse as arrays of objects, and numeric/status null semantics follow `dataset/output_json.md`.
- Query selection is driven by validated values from each request row; SQL values are bound parameters, and each query result is traceable to its case, scope, cutoff, and source records.
- Every campaign brief used in a decision maps to a typed strategy object with a source reference; unsupported or ambiguous brief rules are surfaced for review.
- For each allocation, evidence shows the ad and scope were eligible at the cutoff and budget caps are respected.
- Every reported metric can be reproduced from cited source records and correct denominators.
- Each request records historical campaign performance against the brief-defined objective and identifies the best-supported eligible ad/creative and market combination, or explicitly reports ties, incomparable candidates, or insufficient evidence.
- Future allocation rationale uses that objective-aligned history, applies the secondary limit and caps, and does not present a recommendation as a guaranteed result.
- No post-cutoff data supports the decision; pending results remain distinct from measured zero.
- Allocation plus unallocated budget reconciles to the request budget within documented currency rounding.
- Evaluator emits one evidence-backed verdict per scored case and checks the output contract, evidence timing, metric calculations, citations, and constraints independently.
- Evaluator reports a separate outcome for all six mandatory check groups: case/eligibility, `as_of`, metric formulas/status, citation integrity, budget/caps/secondary limit, and CSV contract/case coverage.
- Every failed or unverifiable check names the case, violated rule, expected value or source when available, observed value, and relevant record IDs.
- Repeating a run against unchanged inputs and code yields stable row ordering and equivalent output.
- Full-run usage reporting reflects actual model calls and token counts; deterministic runs without API use report zero calls/tokens and do not invent costs.
- When optional OpenAI normalization is enabled, validated strategies retain provider/model and prompt/schema version metadata, unresolved fields stay marked for review, and all deterministic guardrails still run.

## Assumptions

- Kickoff files under `dataset/` are authoritative inputs and remain unchanged.
- SQLite databases are accessed read-only; Python's standard `sqlite3` module is sufficient unless inspection reveals otherwise.
- Initial execution is a local batch of 500 scored requests, with 37 sample cases available for development comparisons.
- Decisions should be deterministic where the evidence supports deterministic rules. Any model use remains bounded, recorded, and unable to override deterministic eligibility, budget, or metric validation.

## Open questions

- Which request classes should the implementation treat as separate solution paths (for example outcome optimization, secondary-risk constrained, experiment analysis, creative inspection, or test-feasibility requests)? Identify these from the actual request fields and sample outputs before implementation.
- Should creative media be inspected programmatically, manually through metadata, or through a model, and what tools are available in the execution environment?
- What currency rounding tolerance should the evaluator enforce? Proposed default: USD cents.
- Is optional OpenAI brief normalization enabled for the submission run, and which model/account privacy settings are approved? Proposed default: disabled unless enabled explicitly and API access/privacy conditions are confirmed.

## Boundaries

- **Always:** use parameterized, case-scoped, read-only queries; preserve source provenance; validate inputs and output invariants; distinguish assumptions from measured evidence.
- **Ask first:** add dependencies, make schema or dataset changes, call paid external model APIs, add infrastructure beyond local batch processing, or change the published output contract.
- **Never:** modify kickoff datasets, use future evidence, fabricate metrics/traces/usage, manually patch generated `output.csv`, or upload/finalize a submission without separate explicit authorization.
