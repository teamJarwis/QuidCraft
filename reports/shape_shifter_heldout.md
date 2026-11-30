# Shape-shifter behaviours the seller was never tuned on

Seeds 70001..70005, 200 negotiations per seed, same scenarios for both sellers. The five behaviours are in `bots/shape_variants.py` and were written after the seller was frozen; no tuning run has seen them or these seeds.

| behaviour | QuidCraft | baseline | paired difference (95% CI) | deal rate Q / base | margin kept Q / base | violations | deadlocks Q / base |
|---|---:|---:|---|---|---|---:|---|
| repeat dropper | 50.6 | 42.5 | +8.0 (+6.9 to +9.2) | 72% / 72% | 71% / 61% | 0 | 1 / 10 |
| qty trimmer | 46.2 | 42.9 | +3.3 (+1.4 to +5.2) | 74% / 74% | 70% / 60% | 0 | 4 / 13 |
| add back | 49.1 | 41.6 | +7.5 (+6.4 to +8.6) | 69% / 69% | 71% / 62% | 0 | 0 / 9 |
| flipper | 52.8 | 43.7 | +9.1 (+7.9 to +10.3) | 74% / 74% | 71% / 61% | 0 | 0 / 13 |
| tactical drop | 51.8 | 43.2 | +8.6 (+7.4 to +9.7) | 74% / 74% | 70% / 60% | 0 | 0 / 9 |

A row where the interval includes zero is a tie at this sample size; a negative interval is a behaviour where the baseline is ahead.
