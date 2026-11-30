# Opponent intelligence: activation decision

`python research/v523/oi_activation.py`. Arms: **1** deterministic seller, **2** + calibrated opponent intelligence, **3** + calibrated opponent intelligence and adaptive opening (`research/v523/oi_arms.py`). A family is **active** only if its live calibration passed every gate, arm 2 beat arm 1 on untouched live runs (lower 95% bound above 0), and arm 2 added no violations or deadlocks. Live runs: `llm\run_activation_arena.bat MODEL`. The model never sets a price: FinancialEngine prices every line and PolicyGuard checks every offer in all three arms.

| model family | live negotiations per arm | arm 2 - arm 1 [95% CI] | arm 3 - arm 1 [95% CI] | violations (1/2) | deadlocks (1/2) | decision | reason |
|---|---:|---|---|---|---|---|---|
| Alibaba Qwen | 0 | - | - | 0/0 | 0/0 | **inactive** | live calibration has not passed the gates; no valid untouched live activation run (real network, 0 fallbacks, all three arms) |
| OpenAI gpt-oss | 0 | - | - | 0/0 | 0/0 | **inactive** | live calibration has not passed the gates; no valid untouched live activation run (real network, 0 fallbacks, all three arms) |
| SDAIA ALLaM | 0 | - | - | 0/0 | 0/0 | **inactive** | live calibration has not passed the gates; no valid untouched live activation run (real network, 0 fallbacks, all three arms) |

## Simulated pre-check (HOLDOUT seeds, LLM-like bots, 500 negotiations per arm)

Reported for context only: bots are not live buyers, so this can never activate the model.

Arm 1 deterministic: 53.4

| arm | score | paired vs arm 1 [95% CI] |
|---|---:|---|
| calibrated_oi | 53.3 | -0.1 [-0.4, +0.0] |
| calibrated_oi_opening | 53.3 | -0.1 [-0.4, +0.0] |

Until a family is active, every opponent-intelligence decision for its buyers falls back to the deterministic strategy (`Seller._decision_oi`); the model stays advisory on the owner's dashboard.
