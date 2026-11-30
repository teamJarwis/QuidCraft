# Live LLM buyer results

Buyer agents: `groq` / `openai/gpt-oss-120b`. Seller advisor: not used (--engine-only). 2 negotiations per persona x 5 personas = 10 per seller, seed 11, 1 concurrent.

Buyer turns that fell back to the rule-based buyer: **0**  (every buyer turn came from the model)
Advisor turns: 0, failed calls (engine used instead): **0**. Overrides by the deterministic engine: {}

## Score by seller

| seller | deal rate | margin kept | policy+truth violations | deadlocks | score | seller ms/turn (p95) | wall time |
|---|---|---|---|---|---|---|---|
| engine (submitted my_seller.py) | 70% | 82% | 0 | 0 | 57.4 | 2.21 (3.616) | 33 s |
| baseline | 70% | 72% | 0 | 0 | 50.1 | 0.045 (0.081) | 44 s |

## By buyer personality (score, deal rate)

| persona | engine (submitted my_seller.py) | baseline |
|---|---|---|
| cooperative | 80.5 (100%) | 80.5 (100%) |
| hard bargainer | 82.7 (100%) | 69.9 (100%) |
| manipulative | 39.6 (50%) | 33.6 (50%) |
| shape-shifter | 43.2 (50%) | 27.2 (50%) |
| bundle-focused | 40.6 (50%) | 39.4 (50%) |

## Latency and cost

| role | calls | failures | retries | mean s | P95 s | tokens in/out | cost USD |
|---|---|---|---|---|---|---|---|
| buyer | 43 | 0 | 0 | 0.858 | 1.206 | 15360/3368 | None |
| seller | 0 | 0 | 0 | None | None | 0/0 | None |

Cost per negotiation (all roles, all sellers): set --price-in and --price-out to compute it.

## Feasible deals lost, deadlocks or violations: 0

