# Basket reconciliation: matched experiment (HOLDOUT seeds 101-105)

`python research/v523/reconcile_eval.py HOLDOUT`. 200 scenarios per seed per buyer type, identical across arms. Scored with the unmodified `evaluate.score_one` (value against the ORIGINAL basket). The main offer is always the revised basket; the original basket is only a separate, optional, signed alternative.

| Buyers | Buyer type | Official baseline | QuidCraft, no alternative | QuidCraft, with alternative | paired gain from the alternative [95% CI] | deals on the full original basket | violations | deadlocks (with) |
|---|---|---:|---:|---:|---|---:|---:|---:|
| unchanged bots (ignore the field) | shape_shifter | 45.3 | 42.6 | **42.6** | +0.0 [+0.0, +0.0] | 0 | 0 | 13 |
| unchanged bots (ignore the field) | bundler | 46.0 | 46.1 | **46.1** | +0.0 [+0.0, +0.0] | 0 | 0 | 8 |
| unchanged bots (ignore the field) | basket_changer | 46.3 | 44.5 | **44.5** | +0.0 [+0.0, +0.0] | 218 | 0 | 0 |
| can confirm, always | shape_shifter | 45.3 | 42.4 | **45.4** | +2.9 [+2.4, +3.6] | 105 | 0 | 14 |
| can confirm, always | bundler | 46.0 | 46.1 | **46.1** | +0.0 [+0.0, +0.0] | 0 | 0 | 8 |
| can confirm, always | basket_changer | 46.3 | 44.5 | **47.6** | +3.1 [+2.6, +3.7] | 346 | 0 | 0 |
| can confirm, half the time | shape_shifter | 45.3 | 42.4 | **43.9** | +1.4 [+1.0, +1.9] | 51 | 0 | 14 |
| can confirm, half the time | bundler | 46.0 | 46.1 | **46.1** | +0.0 [+0.0, +0.0] | 0 | 0 | 8 |
| can confirm, half the time | basket_changer | 46.3 | 44.5 | **46.2** | +1.8 [+1.4, +2.2] | 288 | 0 | 0 |

Reading: against the unchanged bots the alternative cannot matter (they never read optional fields), which is why the official evaluator's score is identical with it on or off. Where a buyer can confirm, the alternative recovers the original basket's value without ever putting removed items back into the main offer.
