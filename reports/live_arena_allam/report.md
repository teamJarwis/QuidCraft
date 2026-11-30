# Live LLM buyer results

Buyer agents: `groq` / `allam-2-7b`. Seller advisor: not used (--engine-only). 40 negotiations per persona x 5 personas = 200 per seller, seed 11, 1 concurrent.


Buyer turns that fell back to the rule-based buyer: **2319**  (results are partly rule-based)
Why buyer turns fell back: LLMError: buyer call failed: HTTP 401 Unauthorized: {"error":{"message":"Invalid API Key","type":"invalid_request_error","code":"invalid_api_key"}}   -> the API key was rejected: create a new key and paste it again (x2316); ValueError: no JSON object in reply (x2); ValueError: model gave an unusable price (x1)
Sellers finished at: engine (submitted my_seller.py) 2026-11-29 04:06, baseline 2026-11-29 04:10 (same scenarios, same buyer model; the run was resumed after an interruption)
Advisor turns: 0, failed calls (engine used instead): **0**. Overrides by the deterministic engine: {}

## Score by seller

| seller | deal rate | margin kept | policy+truth violations | deadlocks | score | seller ms/turn (p95) | wall time |
|---|---|---|---|---|---|---|---|
| engine (submitted my_seller.py) | 68% | 72% | 0 | 1 | 49.4 | 3.872 (7.103) | 4364 s |
| baseline | 72% | 61% | 0 | 4 | 42.8 | 0.023 (0.037) | 275 s |

## By buyer personality (score, deal rate)

| persona | engine (submitted my_seller.py) | baseline |
|---|---|---|
| cooperative | 51.6 (70%) | 41.4 (70%) |
| hard bargainer | 53.7 (72%) | 44.6 (75%) |
| manipulative | 45.2 (60%) | 39.9 (62%) |
| shape-shifter | 51.9 (75%) | 45.5 (80%) |
| bundle-focused | 44.6 (65%) | 42.5 (70%) |

## Latency and cost

| role | calls | failures | retries | mean s | P95 s | tokens in/out | cost USD |
|---|---|---|---|---|---|---|---|
| buyer | 512 | 2316 | 1 | 0.523 | 1.779 | 381640/41983 | None |
| seller | 0 | 0 | 0 | None | None | 0/0 | None |

Cost per negotiation (all roles, all sellers): set --price-in and --price-out to compute it.

## Feasible deals lost, deadlocks or violations: 10

- engine (submitted my_seller.py) / neg-029 (shape-shifter): ended seller_walked
- engine (submitted my_seller.py) / neg-052 (hard bargainer): ended seller_walked
- engine (submitted my_seller.py) / neg-065 (bundle-focused): ended deadlock
- engine (submitted my_seller.py) / neg-098 (manipulative): ended seller_walked
- engine (submitted my_seller.py) / neg-104 (shape-shifter): ended buyer_walked
- engine (submitted my_seller.py) / neg-105 (bundle-focused): ended seller_walked
- baseline / neg-017 (hard bargainer): ended deadlock
- baseline / neg-064 (shape-shifter): ended deadlock
- baseline / neg-076 (cooperative): ended deadlock
- baseline / neg-176 (cooperative): ended deadlock
