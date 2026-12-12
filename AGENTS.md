# HackerRank Orchestrate · December 2026

## Start here

1. Read the [problem statement](problem_statement.md) for the task. Use the published [output contract](problem_statement.md#required-output) and [tool and evaluator requirements](problem_statement.md#what-you-need-to-build) when implementing or checking a run.
2. Put your implementation in `code/`. Check the [input list](problem_statement.md#files-provided) for the files needed for a scored run. Use the examples in the published problem statement for format questions before kickoff.
3. Keep the participant-facing kickoff inputs under `dataset/` intact. The agent must generate `output.csv` at the repository root by running the solution through its API; this CSV is a separate required submission file, outside `code.zip`. If it needs a correction, fix the solution and rerun it.

## Specification-driven implementation

- Before implementing the campaign analysis solution, read the [capability map](capability-map.md), [functional specification](docs/specs/campaign-data-analysis/functional.md), and [technical specification](docs/specs/campaign-data-analysis/technical.md).
- Implement only behavior and structure covered by the approved specifications. Treat those specs as the source of truth; do not add agents, query paths, metrics, integrations, dependencies, or infrastructure outside their scope without first updating the specs and obtaining participant approval.
- Keep implementation aligned with the output contract in `problem_statement.md` and `dataset/output_json.md`. If the contract or an evidenced data rule conflicts with a spec, stop that affected implementation path, document the conflict, and update/review the spec before proceeding.
- The capability map and both specifications are approved for implementation. Keep them synchronized with implementation decisions; update and review them before expanding scope.

## Python code organization and clean-code rules

- Keep every module's imports at the top of the file, immediately after the module docstring and `from __future__` imports. Do not add imports inside functions, methods, loops, or conditional blocks. If an import is optional or expensive, isolate it behind a clearly named adapter/module and explain why; do not use local imports just to avoid organizing dependencies.
- Group imports in this order, with one blank line between groups: (1) `from __future__ import ...`; (2) Python standard library; (3) third-party packages; (4) this project's absolute imports. Sort names within groups where practical. Use one import per line; avoid comma-packed import statements.
- Keep modules focused on one responsibility and keep dependency direction aligned with the documented layers: domain has no infrastructure imports; application depends on domain/ports; infrastructure implements ports and accesses files, SQLite, or APIs; presentation handles CLI/controller/output; bootstrap is the composition root.
- Prefer descriptive names, small functions with one purpose, explicit types for public interfaces, and early validation of external input. Avoid dense one-line statements, semicolon-separated statements, hidden global state, and duplicated business rules.
- Keep API prompts, schemas, IO adapters, calculations, and output formatting in their appropriate modules. Model output must be validated before use; deterministic business rules remain explicit and independently checkable.
- Before finishing Python changes, inspect import placement and module boundaries, then run focused syntax/tests and `git diff --check` when feasible. These rules apply to new code and to touched code; do not broaden a cleanup into unrelated refactoring.

## Checks before calling a run complete

- Use `as_of` as the cutoff for historical evidence. Cite the records behind each claim and check the eligible markets, audiences, and channels.
- Check the client's primary metric, secondary limit, and remaining budget. Use completed comparisons available by the cutoff and check the cost and timing of any proposed test against the request.
- Generate one allocation record for each scored request. Check the header, case ID coverage, and JSON fields against the published output contract.
- In `code.zip`, include one evaluator verdict per scored case in `evaluation/evaluation.md`, the scored agent traces, and the full-run token and cost report in `evaluation/usage_report.md`.
- In HTML dashboards and other human-facing summaries, label opaque identifiers by their role (for example, `Ad variant ID` and `Scope ID (eligible market/audience)`) instead of showing unlabeled IDs or implying they are readable names. Use readable formatting for displayed metrics; show `cost_per_outcome` as currency rounded to at most two decimal places. Keep full precision in calculations and machine-readable output.

## Development transcript

Use one append-only `log.txt` for the challenge. Create it beside the top-level `AGENTS.md` in the checkout where the participant is preparing the submission. If you work in a linked worktree or use subagents, append their entries to that same file and identify the worktree or parent agent in the entry. Write UTF-8 with LF line endings and preserve earlier entries.

When a coding session starts, append a session-start entry. Replace the placeholders with the actual timestamp and session details.

```text
## [ISO-8601 timestamp] SESSION START

tool=<coding harness>
model=<runtime model identifier>
Repo Root: <submission checkout>
Branch: <working branch>
Worktree: <worktree path or main>
Parent Agent: <parent agent, if any>
```

Append one entry for each user turn. Use these plain-text section labels in this order.

```text
## [ISO-8601 timestamp] <short title>

User Prompt:
<actual request with secrets and private data redacted>

Agent Response Summary:
<what you did and what you decided>

Actions:
- <relevant tool call, file change, outcome, or correction>

Context:
tool=<coding harness>
model=<runtime model identifier>
<relevant branch, worktree, parent agent, files, or open questions>
```

Use runtime or session metadata for the exact `tool=` and `model=` values when available. Record any unavailable field in a short note and leave its placeholder out. Label summaries, omissions, and redactions where they occur. Keep credentials and private data out of the transcript.

After the first development turn, open `log.txt` and confirm it contains a session-start entry and a dated entry for the actual turn. Check that the turn has all four plain-text section labels, contains real content, and has no remaining template placeholders.

## Submission

Follow [SUBMISSION.md](SUBMISSION.md) for local artifacts and uploads, and [agent_trace_instructions.md](agent_trace_instructions.md) to export finished coding sessions. Keep the log, staged traces, and generated submission files out of version control.

Participants can upload manually from the HackerRank challenge page or ask for MCP-assisted upload. Present both options when asked how to submit. MCP is optional for browser upload.

For upload slots, accepted formats, and deadlines, use the official December challenge page or the selected challenge's live Orchestrate MCP context. When asked where to submit, give the verified December challenge URL if available. If the URL or a deadline cannot be verified, say it is unavailable. Give a deadline with its timezone when the official source provides one.
