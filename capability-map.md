# Capability Map: Campaign Data Analysis Agent

This approved map decomposes the campaign decision system into independently verifiable capabilities. The runtime is a layered Python application; its controller coordinates services, services depend on repository interfaces, and concrete repositories are injected at composition time.

| Module id | Responsibility | Depends on |
|---|---|---|
| `request-contract` | Parse and validate each `marketing_requests.csv` row and classify its request/query needs | — |
| `strategy-catalog` | Parse campaign briefs into typed client strategy objects: objective, qualifying event, attribution/deduplication, windows, returns, secondary guardrails, and budget | `request-contract` |
| `evidence-querying` | Build strategy-aware evidence plans and run efficient parameterized Python/SQLite queries through repository ports | `request-contract`, `strategy-catalog` |
| `metric-analysis` | Act as deterministic statistical analysis service over joined evidence; calculate metrics and provenance | `evidence-querying`, `strategy-catalog` |
| `client-decision` | Apply the client's typed strategy, eligible scopes, outcomes, guardrails, and budget to recommend a plan | `metric-analysis`, `strategy-catalog` |
| `output-generation` | Serialize plans and per-case traces to the exact required CSV columns and usage artifacts with stable ordering | `client-decision` |
| `independent-evaluation` | Re-query source evidence through separately composed repositories and verify retrieval, metrics, constraints, citations, and output contract | `evidence-querying`, `output-generation` |
| `dashboard-publishing` | Publish the self-contained evaluator metrics dashboard as a GitHub Pages site when its HTML changes | `independent-evaluation` |

Build order: `request-contract` → `strategy-catalog` → `evidence-querying` → `metric-analysis` → `client-decision` → `output-generation` → `independent-evaluation`.

Layering rule: controllers depend on application services; services depend on protocols/interfaces and domain models; repository implementations own CSV/SQLite/filesystem access; a composition root injects concrete adapters. Domain and service logic must not import SQLite or filesystem details.
