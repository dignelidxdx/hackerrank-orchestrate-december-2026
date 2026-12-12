# HackerRank Orchestrate - December 2026

## Are the Campaigns Working?

Build an agent that tells a marketing agency where to spend its clients’ remaining campaign budgets.

Across 30 client campaigns, decide which ads to fund, where to run them, and how much to spend. Use each client’s goal, the metric they need to protect, and the evidence available at the decision date.

Inspect the copy, image, or video when it could change your recommendation. Use completed A/B comparisons to explain what the evidence supports, or propose a future test when the client needs more evidence.

Read [`problem_statement.md`](./problem_statement.md) for the complete challenge contract.

---

## Quick Start

Clone the repository and open it at the root.

```bash
git clone https://github.com/interviewstreet/hackerrank-orchestrate-december26.git
cd hackerrank-orchestrate-december26
```

Start your AI coding tool from the repository root. Follow the per-turn logging format in [`AGENTS.md`](./AGENTS.md).

Build your agent and evaluator in `code/`. Use the Python starter files or another language, and document your setup and run commands in your solution README.

- Read the supplied files in `dataset/` and use the sample requests and worked plans to check your implementation.
- Generate one campaign plan for each request in `dataset/marketing_requests.csv`. Write the generated file to `output.csv` in the repository root.
- Run your evaluator on the agent traces for the scored requests and include the results in `code.zip`.

After implementing the Python starter, run it with the command below.

```bash
python3 code/main.py
```

The blank template at [`dataset/output.csv`](./dataset/output.csv) shows the required header. Submit the `output.csv` generated at the repository root.

---

## Dataset

The supplied performance figures are synthetic. Each request is a separate client decision from the campaign archive. Use `case_id` to find the evidence for that request and `campaign_id` to find the shared brief.

| File or folder | Contents |
| --- | --- |
| [`marketing_requests.csv`](./dataset/marketing_requests.csv) | 500 scored requests with decision dates, budgets, and metric rules |
| [`sample_marketing_requests.csv`](./dataset/sample_marketing_requests.csv) | 37 sample requests |
| [`sample_output.csv`](./dataset/sample_output.csv) | 37 worked plans matched to the sample requests by `case_id` |
| [`campaign_briefs/`](./dataset/campaign_briefs/) | Goals, target audiences, success criteria, budgets, and deadlines for 30 campaigns |
| [`ads.sqlite`](./dataset/ads.sqlite) | Client and competitor ad copy, call-to-action labels, and media paths |
| [`media/`](./dataset/media/) | Creative assets referenced in the ad catalog |
| [`case_scopes.sqlite`](./dataset/case_scopes.sqlite) | Markets, audiences, placements, eligibility, and scope caps |
| [`delivery_report.sqlite`](./dataset/delivery_report.sqlite) | Ads that ran, delivery dates, impressions, engagement, and spend |
| [`outcome_reports.sqlite`](./dataset/outcome_reports.sqlite) | Funnel counts and qualifying outcomes by reporting date |
| [`secondary_reports.sqlite`](./dataset/secondary_reports.sqlite) | Secondary metric counts, denominators, and observation windows |
| [`ad_limits.sqlite`](./dataset/ad_limits.sqlite) | Ad-specific spending and fulfillment limits |
| [`ab_tests.sqlite`](./dataset/ab_tests.sqlite) | Completed A/B comparisons and the deliveries assigned to each arm |
| [`video_segment_metrics.sqlite`](./dataset/video_segment_metrics.sqlite) | Playback and CTA engagement by timestamp range for selected videos |
| [`output.csv`](./dataset/output.csv) | Blank submission template |

See the [problem statement](problem_statement.md#input) for how to use the request fields and reporting cutoff.

---

## Output

Write `output.csv` with these columns in this exact order.

```text
case_id,allocations_json,unallocated_budget_usd,decision_metrics_json,creative_recommendations_json,comparisons_json,evidence_refs_json,rationale
```

Include exactly 500 data rows, one per scored `case_id`. Each plan gives the recommended ad variants, scopes, and amounts, plus the unallocated budget, supporting metrics and citations, and a brief rationale. Include a creative recommendation or A/B comparison where the request calls for one.

Each `_json` column holds a JSON array of objects. Use `[]` for an empty array, `null` for a pending or undefined value, and `0` for a measured zero. Use the [JSON field guide](./dataset/output_json.md) as references.

---

## Published metrics dashboard

Open the [interactive metrics dashboard](https://dignelidxdx.github.io/hackerrank-orchestrate-december-2026/) to review the scored run. The screenshot below shows the published dashboard.

![Campaign metrics dashboard showing aggregate results for 500 requests](./docs/assets/metrics-dashboard.png)

### Outcome in this run

- **500 requests** across **30 campaign briefs** were processed.
- The independent evaluator reports **500 passed, 0 failed, and 0 needing review**. It checks scope eligibility, the `as_of` cutoff, metric values and statuses, citation integrity, budget and secondary limits, and CSV structure and coverage.
- The dashboard reports **$54,550.00 allocated** (77.78% of **$70,136.00**) and **$15,586.00 left unallocated**. Unallocated funds indicate that the rules and evidence did not support spending the remainder.
- The requests cover three objectives: highest net contribution, lowest cost per outcome, and highest confirmed volume. The dashboard lets reviewers filter and inspect individual cases, recommended options, metrics, and rationale.

These are computed results from the challenge's supplied CSV and SQLite dataset. The campaign performance figures in that dataset are synthetic; they are not live results from real client campaigns. The submitted `output.csv` contains one allocation plan per scored request.

### How the result is produced

1. `code/main.py` starts the agent through `campaign_agent.bootstrap.main`.
2. `CsvRequestRepository` reads `dataset/marketing_requests.csv`, including each case's campaign, decision date (`as_of`), budget, objective, and metric rules. `MarkdownBriefRepository` loads the matching campaign brief, while `SqliteCampaignDataRepository` retrieves eligible scopes, ads, delivery, outcome, secondary metric, spending-limit, comparison, and video evidence from the supplied database files.
3. `CampaignAnalysisService.analyze` calculates evidence-backed metrics for eligible ad and scope combinations. `CampaignDecisionService.decide` ranks candidates against the campaign objective and secondary guardrail, applies spend caps, and leaves unsupported budget unallocated.
4. `CampaignRunService.execute` runs the case flow and writes `output.csv` plus per-case traces. The separate `code/evaluation/main.py` independently re-reads the evidence and checks the generated plans; the dashboard presents the saved run and evaluation for review.

### GitHub Pages workflow

The repository uses the **Static HTML** publishing approach in [`.github/workflows/publish-metrics-dashboard.yml`](./.github/workflows/publish-metrics-dashboard.yml). On a `main` push that changes the dashboard or its workflow, GitHub Actions copies only `code/evaluation/metrics_dashboard.html` to `index.html`, uploads that static site artifact, and deploys it to GitHub Pages. The workflow can also be started manually from the Actions tab. Its `github-pages` environment exposes the published URL after a successful deployment. The HTML dashboard is a presentation layer; it does not recalculate allocations or change `output.csv`.

---

## Evaluation

Scoring considers whether each plan uses eligible ads and placements, reconciles to the request budget, and supports the client’s objective and secondary limit. It also considers whether the metrics, creative recommendations, comparison findings or test proposals, citations, and rationale follow from the evidence available by `as_of`.

Build and run an evaluator on your agent’s full scored run. Check how the agent retrieved evidence, reasoned about the available results, and reached its final decision. Include the following files in `code.zip`.

```text
evaluation/evaluation.md
evaluation/usage_report.md
```
---

## Chat Transcript

Keep an append-only `log.txt` beside `AGENTS.md`. Each turn should include `User Prompt`, `Agent Response Summary`, `Actions`, and `Context`. Mark any summaries, omissions, and redactions. Follow the [development transcript format](./AGENTS.md#development-transcript).

Export the coding-agent sessions you used to build the solution into `agent-trace.zip`. Put it alongside `log.txt` at the root of `chat_transcript.zip`. Follow the [trace export instructions](./agent_trace_instructions.md).

```text
chat_transcript.zip
├── log.txt
└── agent-trace.zip
```

---

## Packaging and Submission

| Item | Description |
| --- | --- |
| `code.zip` | Runnable agent, evaluator, and tools, plus prompts, dependencies, configuration templates, a solution README, scored agent traces, and both evaluation reports |
| `output.csv` | Generated campaign plans for the 500 scored requests |
| `chat_transcript.zip` | Development log and exported coding-agent session traces |

Include setup instructions and commands to reproduce `output.csv` and the evaluator results in your solution README. Explain how your agent uses comparisons, how your evaluator reviews decisions, and any nondeterminism that affects reproducibility.

From the repository root, archive the contents of `code/` so the reports land at `evaluation/evaluation.md` and `evaluation/usage_report.md` inside the ZIP. Follow the [Code ZIP instructions](SUBMISSION.md#code-zip) to exclude local files, and move any earlier `code.zip` aside before packaging.

**macOS and Linux**

```bash
(cd code && zip -r ../code.zip . -x '__pycache__/*' '*/__pycache__/*' '.venv/*' '*/.venv/*' 'node_modules/*' '*/node_modules/*')
```

**Windows PowerShell**

```powershell
Compress-Archive -Path .\code\* -DestinationPath .\code.zip
```

### Submit with Orchestrate MCP

1. Open the [December challenge](https://www.hackerrank.com/contests/hackerrank-orchestrate-december26/challenges/are-the-campaigns-working), click **Setup MCP**, and follow the instructions for your coding assistant. If prompted, sign in with the HackerRank account you registered with and authorize the connection.
2. Open this repository in your assistant. When your solution is ready, ask **“Help me prepare my December Orchestrate submission.”** Your assistant can check the live requirements and help prepare `code.zip`, `output.csv`, and `chat_transcript.zip` using [SUBMISSION.md](SUBMISSION.md).
3. Review the files, then ask **“Upload my prepared files and ask me before final submission.”** Check the file list and any warnings before confirming. After final submission, complete the AI interview before its deadline.

You can also upload directly on the challenge page. See [Step 3 · Submit your work](https://help.hackerrank.com/articles/3728112689-hackerrank-orchestrate?lang=en#step-3-submit-your-work) for both options.
