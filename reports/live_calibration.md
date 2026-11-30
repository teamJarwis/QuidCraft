# Live opponent calibration

`python research/v523/live_calibration.py`. Live LLM-buyer runs only (real network, 0 fallback turns, recorded after the LLM-buyer fix), split by negotiation 60/20/20 into train, calibration and holdout. Platt recalibration of the bot-trained model, shrunk toward no change. A family is marked *calibrated* only if its holdout has at least 60 events and 8 positive labels and its Brier skill is positive (lower 95% bound above -0.05); otherwise *fallback*. **Advisory only**: no price or stopping decision reads it.

Live offer events available: 110 from 47 negotiations, families: OpenAI gpt-oss.

## OpenAI gpt-oss

Events: train 67, calibration 26, holdout 17.

| target | holdout events (positives) | observed | bot model mean | recalibrated mean | Brier skill, bot model | Brier skill, recalibrated [95% CI] | status |
|---|---|---|---|---|---|---|---|
| accept | 17 (1) | 0.059 | 0.057 | 0.016 | +0.115 | +0.053 [+0.049, +0.058] | **fallback** (too few holdout events) |
| exit | 17 (3) | 0.176 | 0.028 | 0.125 | -0.121 | -0.005 [-0.204, +0.108] | **fallback** (too few holdout events) |

## Distribution shift: bot training data vs live buyers

PSI per feature (below 0.1: stable; 0.1-0.25: moderate shift; above 0.25: major shift).

| feature | PSI | bot mean | live mean |
|---|---|---|---|
| `gap` | 0.35 (major) | 0.278 | 0.201 |
| `gap_w` | 0.32 (major) | 0.188 | 0.145 |
| `r` | 0.97 (major) | 0.402 | 0.195 |
| `stagnant` | 0.10 (moderate) | 0.057 | 0.051 |
| `n_bids` | 0.86 (major) | 0.385 | 0.195 |
| `open_vs_floor` | 1.52 (major) | 0.724 | 0.932 |
| `flat` | 0.42 (major) | 0.075 | 0.006 |

At run time a negotiation whose features fall outside the live training range is reported with `in_range: false` and the fallback probability.

## What this means

Live data is the limiting factor. Every family with too few holdout events or positive labels stays in fallback until more live runs exist (`llm\run_model_arena.bat MODEL`); re-run this script after each run. Until a family is calibrated AND a decision using it improves untouched live runs, it remains advisory.
