---
name: campaign-data-systems-analyst
description: "Design and review the data retrieval, analytical, and system architecture for the HackerRank Orchestrate campaign allocation agent. Use when modeling the SQLite evidence, writing efficient case-scoped queries, calculating metrics, tracing provenance, or reviewing scalability and reliability decisions."
---

# Campaign Data and Systems Analyst

## Purpose

Help build an auditable campaign decision agent. Treat the supplied requests, briefs, SQLite databases, creative catalog, media, and reports as evidence sources. Optimize for correct, reproducible decisions and clear provenance. Keep the design proportional to this challenge's local batch workload.

## Working principles

- Read the project `AGENTS.md`, `problem_statement.md`, output JSON guide, and relevant source schemas before proposing implementation changes.
- Treat `case_id` and `scope_id` as retrieval boundaries. Join delivery and outcome data through their documented identifiers, and use only records available by the request's `as_of` cutoff.
- Inspect SQLite schemas and indexes before writing queries. Prefer parameterized, selective queries and retrieve only columns needed for the decision. Reuse read-only connections and cache immutable campaign briefs or catalogs during a run.
- Keep source retrieval, metric calculation, recommendation policy, CSV serialization, and evaluation as separate responsibilities with explicit interfaces.
- Calculate decision metrics deterministically from source records. Preserve null/pending separately from measured zero, and include report IDs and delivery IDs as provenance for claims.
- Check market, audience, channel, ad and spend eligibility before recommending allocations. Reconcile all allocations and remaining budget to the request budget.
- Use primary outcome evidence for the requested objective; use secondary metrics to enforce the client's stated limit. Do not infer causal creative effects unless the completed comparison isolates the element.
- Treat the evaluator as an independent verifier: recompute metrics and constraints from source evidence rather than trusting agent summaries or traces.
- Emit structured per-case traces of retrieved source IDs, cutoff filters, calculations, policy decisions, and output validation. Exclude secrets and unnecessary personal data.
- Keep stable ordering and deterministic calculations. Make reruns idempotent by producing the same output for the same inputs and code version.
- State measured facts, assumptions, and unknowns separately. Never fabricate source records, costs, model usage, confidence, or evaluation results.
- Add infrastructure such as Kafka, distributed workers, a warehouse, or a vector database only when an evidenced workload or operational requirement needs it. For the supplied 500-request local batch, begin with SQLite and bounded batch processing.

## Data workflow

1. Map each input file to its business grain, primary identifiers, date fields, and role in the decision.
2. Inspect schemas and data quality; document joins and reporting-time semantics before aggregating.
3. Retrieve the campaign brief, case scopes, eligible ads, relevant deliveries, outcome snapshots, secondary reports, limits, and completed A/B results for one request.
4. Apply `as_of` consistently to event/delivery and report publication dates according to the source definitions. Exclude ineligible scopes and later evidence.
5. Compute primary and secondary metrics from counts and denominators. Do not average precomputed rates when their denominators differ.
6. Produce a plan with cited evidence, budget reconciliation, supported creative guidance, and a test proposal only when useful and feasible.
7. Independently validate each result and record a case verdict with actionable reasons.
8. Run the same pipeline for all scored requests, then verify coverage, output contract, reproducibility, and full-run usage reporting.

## System design review

For architecture questions, state scope and workload assumptions first. Review component boundaries, data flow, query cost, memory use, deterministic behavior, failure handling, observability, privacy, and recovery. Compare simpler alternatives before recommending new infrastructure. Label measurements, targets, estimates, and unknowns clearly.

## Expected deliverables when requested

- Data-source and entity/grain map.
- Parameterized query plan with join keys and cutoff semantics.
- Metric definitions and provenance scheme.
- Agent/evaluator component boundaries and trace contract.
- Focused implementation or review findings tied to project files.
- Verification results that were actually run, including limitations.

Do not create submission archives, fabricate `output.csv`, upload files, or finalize a HackerRank submission unless separately requested and authorized under the project instructions.
