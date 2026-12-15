# Shape-shifter behaviours the seller was never tuned on

> Build v6.6 · seller `my_seller.py` SHA-256 `db72ca59f7c34c1f` · generated 2026-12-16

Seeds 70001..70005, 200 negotiations per seed, same scenarios for both sellers. The five behaviours are in `bots/shape_variants.py` and were written after the seller was frozen; no tuning run has seen them or these seeds.

| behaviour | QuidCraft | baseline | paired difference (95% CI) | deal rate Q / base | margin kept Q / base | violations | deadlocks Q / base |
|---|---:|---:|---|---|---|---:|---|
| repeat dropper | 50.5 | 42.5 | +8.0 (+6.6 to +9.2) | 71% / 72% | 71% / 61% | 0 | 1 / 10 |
| qty trimmer | 46.5 | 42.9 | +3.6 (+1.7 to +5.5) | 74% / 74% | 71% / 60% | 0 | 4 / 13 |
| add back | 49.2 | 41.6 | +7.5 (+6.3 to +8.8) | 68% / 69% | 72% / 62% | 0 | 0 / 9 |
| flipper | 52.8 | 43.7 | +9.1 (+7.8 to +10.4) | 74% / 74% | 71% / 61% | 0 | 0 / 13 |
| tactical drop | 52.3 | 43.2 | +9.1 (+7.9 to +10.2) | 74% / 74% | 71% / 60% | 0 | 0 / 9 |

A row where the interval includes zero is a tie at this sample size; a negative interval is a behaviour where the baseline is ahead.
