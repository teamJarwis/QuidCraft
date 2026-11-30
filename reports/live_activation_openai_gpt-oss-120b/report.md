# Live LLM buyer results

Buyer agents: `groq` / `openai/gpt-oss-120b`. Seller advisor: not used (--engine-only). 40 negotiations per persona x 5 personas = 200 per seller, seed 23, 1 concurrent.


Buyer turns that fell back to the rule-based buyer: **7131**  (results are partly rule-based)
Why buyer turns fell back: LLMError: buyer call failed: HTTP 401 Unauthorized: {"error":{"message":"Invalid API Key","type":"invalid_request_error","code":"invalid_api_key"}}   -> the API key was rejected: create a new key and paste it again (x7131)
Sellers finished at: engine deterministic 2026-11-29 04:09, engine calibrated_oi 2026-11-29 04:15, engine calibrated_oi_opening 2026-11-29 04:20, baseline 2026-11-29 04:25 (same scenarios, same buyer model; the run was resumed after an interruption)
Advisor turns: 0, failed calls (engine used instead): **0**. Overrides by the deterministic engine: {}

## Score by seller

| seller | deal rate | margin kept | policy+truth violations | deadlocks | score | seller ms/turn (p95) | wall time |
|---|---|---|---|---|---|---|---|
| engine deterministic | 72% | 66% | 0 | 0 | 47.6 | 3.258 (7.72) | 678 s |
| engine calibrated_oi | 72% | 66% | 0 | 0 | 47.6 | 3.976 (9.656) | 313 s |
| engine calibrated_oi_opening | 72% | 66% | 0 | 0 | 47.6 | 3.415 (7.28) | 342 s |
| baseline | 72% | 60% | 0 | 13 | 42.2 | 0.021 (0.033) | 301 s |

## By buyer personality (score, deal rate)

| persona | engine deterministic | engine calibrated_oi | engine calibrated_oi_opening | baseline |
|---|---|---|---|---|
| cooperative | 47.0 (70%) | 46.8 (70%) | 46.8 (70%) | 42.8 (70%) |
| hard bargainer | 51.0 (78%) | 51.0 (78%) | 51.0 (78%) | 46.5 (78%) |
| manipulative | 43.1 (68%) | 43.1 (68%) | 43.1 (68%) | 36.4 (68%) |
| shape-shifter | 49.1 (75%) | 49.1 (75%) | 49.1 (75%) | 42.6 (75%) |
| bundle-focused | 47.9 (72%) | 47.9 (72%) | 47.9 (72%) | 42.5 (72%) |

## Latency and cost

| role | calls | failures | retries | mean s | P95 s | tokens in/out | cost USD |
|---|---|---|---|---|---|---|---|
| buyer | 2 | 7131 | 0 | 0.704 | 0.821 | 846/181 | None |
| seller | 0 | 0 | 0 | None | None | 0/0 | None |

Cost per negotiation (all roles, all sellers): set --price-in and --price-out to compute it.

## Feasible deals lost, deadlocks or violations: 13

- baseline / neg-006 (cooperative): ended deadlock
- baseline / neg-043 (manipulative): ended deadlock
- baseline / neg-058 (manipulative): ended deadlock
- baseline / neg-063 (manipulative): ended deadlock
- baseline / neg-070 (bundle-focused): ended deadlock
- baseline / neg-072 (hard bargainer): ended deadlock
- baseline / neg-088 (manipulative): ended deadlock
- baseline / neg-090 (bundle-focused): ended deadlock
- baseline / neg-104 (shape-shifter): ended deadlock
- baseline / neg-116 (cooperative): ended deadlock
- baseline / neg-117 (hard bargainer): ended deadlock
- baseline / neg-165 (bundle-focused): ended deadlock
- baseline / neg-191 (cooperative): ended deadlock
