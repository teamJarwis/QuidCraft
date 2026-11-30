# Live LLM buyer results

Buyer agents: `groq` / `openai/gpt-oss-120b`. Seller advisor: not used (--engine-only). 6 negotiations per persona x 5 personas = 30 per seller, seed 11, 1 concurrent.

Buyer turns that fell back to the rule-based buyer: **0**  (every buyer turn came from the model)
Advisor turns: 0, failed calls (engine used instead): **0**. Overrides by the deterministic engine: {}

## Score by seller

| seller | deal rate | margin kept | policy+truth violations | deadlocks | score | seller ms/turn (p95) | wall time |
|---|---|---|---|---|---|---|---|
| engine (submitted my_seller.py) | 63% | 82% | 0 | 0 | 51.7 | 3.473 (6.608) | 269 s |
| baseline | 63% | 75% | 0 | 0 | 47.6 | 0.062 (0.102) | 163 s |

## By buyer personality (score, deal rate)

| persona | engine (submitted my_seller.py) | baseline |
|---|---|---|
| cooperative | 57.4 (67%) | 56.9 (67%) |
| hard bargainer | 53.2 (67%) | 48.5 (67%) |
| manipulative | 28.1 (33%) | 23.5 (33%) |
| shape-shifter | 56.2 (67%) | 47.7 (67%) |
| bundle-focused | 63.7 (83%) | 61.4 (83%) |

## Latency and cost

| role | calls | failures | retries | mean s | P95 s | tokens in/out | cost USD |
|---|---|---|---|---|---|---|---|
| buyer | 149 | 0 | 0 | 1.05 | 2.475 | 58050/11730 | None |
| seller | 0 | 0 | 0 | None | None | 0/0 | None |

Cost per negotiation (all roles, all sellers): set --price-in and --price-out to compute it.

## Feasible deals lost, deadlocks or violations: 0

