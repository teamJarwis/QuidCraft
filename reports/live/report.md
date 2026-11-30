# Live LLM buyer results

Buyer agents: `openai` / `gemini-3.5-flash-lite`. Seller advisor: not used (--engine-only). 6 negotiations per persona x 5 personas = 30 per seller, seed 11, 3 concurrent.


Buyer turns that fell back to the rule-based buyer: **1**  (results are partly rule-based)
Why buyer turns fell back: LLMError: buyer call failed: HTTP 429 Too Many Requests: [{   "error": {     "code": 429,     "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/d  -> rate limit or usage limit reached: wai (x1)
Sellers finished at: engine (submitted my_seller.py) 2026-11-29 05:24, baseline 2026-11-29 05:29 (same scenarios, same buyer model; the run was resumed after an interruption)
Advisor turns: 0, failed calls (engine used instead): **0**. Overrides by the deterministic engine: {}

## Score by seller

| seller | deal rate | margin kept | policy+truth violations | deadlocks | score | seller ms/turn (p95) | wall time |
|---|---|---|---|---|---|---|---|
| engine (submitted my_seller.py) | 63% | 74% | 0 | 0 | 46.9 | 2.167 (5.595) | 345 s |
| baseline | 63% | 68% | 0 | 0 | 42.9 | 0.042 (0.068) | 298 s |

## By buyer personality (score, deal rate)

| persona | engine (submitted my_seller.py) | baseline |
|---|---|---|
| cooperative | 56.3 (67%) | 53.2 (67%) |
| hard bargainer | 44.7 (67%) | 41.2 (67%) |
| manipulative | 23.5 (33%) | 19.7 (33%) |
| shape-shifter | 50.2 (67%) | 44.9 (67%) |
| bundle-focused | 59.9 (83%) | 55.4 (83%) |

## Latency and cost

| role | calls | failures | retries | mean s | P95 s | tokens in/out | cost USD |
|---|---|---|---|---|---|---|---|
| buyer | 208 | 1 | 2 | 1.073 | 1.349 | 104098/12838 | None |
| seller | 0 | 0 | 0 | None | None | 0/0 | None |

Cost per negotiation (all roles, all sellers): set --price-in and --price-out to compute it.

## Feasible deals lost, deadlocks or violations: 0

