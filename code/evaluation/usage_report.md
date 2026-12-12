# Full-run token and cost report

Run: full API-enabled batch against `dataset/marketing_requests.csv` on 2026-12-12.

| Provider | Model | Calls | Input tokens | Output tokens | Total tokens | Estimated cost |
|---|---|---:|---:|---:|---:|---:|
| OpenAI | gpt-6.1-terra | 30 | 14,645 | 11,942 | 26,587 | USD 0.07436 |

- Requests processed: 500
- Distinct campaign briefs normalized: 30
- Average tokens per request row: 53.17 (brief normalization tokens amortized across 500 cases)
- Estimated model cost per request row: USD 0.000149
- Estimated cost uses the published standard rates of USD 1 per million input tokens and USD 5 per million output tokens for `gpt-6.1-terra`; taxes or account-specific adjustments may differ. See the [official model pricing](https://platform.openai.com/docs/models/gpt-6.1-terra).
- 436 case traces have `extraction_status=openai_structured`. Another 64 traces (campaigns `campaign_03`, `campaign_08`, `campaign_10`, and `campaign_12`) have `needs_review` because their briefs contain unresolved strategy details; those briefs were still processed by the API.
- Independent evaluator: 500 pass, 0 fail, 0 needs review.

## Isolated probe (separate from the full run)

Before the full batch, one non-cached `campaign_02` probe returned HTTP 200 on `gpt-6.1-terra` with 513 input and 327 output tokens (840 total), approximately USD 0.00215 at the same published rates. The probe did not modify the batch CSV, traces, or strategy cache.

The earlier full batch used `gpt-4` and failed before receiving API responses. It is superseded by the successful API-enabled run reported above.
