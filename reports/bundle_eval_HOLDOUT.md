# Bundle intelligence: matched experiment (HOLDOUT seeds 101-105)

`python research/v523/bundle_eval.py HOLDOUT 5`. 1,050 negotiations per arm, identical scenarios and buyer seeds in every arm. `A` = ComboPlanner (the previous rule); `B` = AdaptiveBundleOptimizer at the given minimum expected incremental profit (₹). Every combo is an optional side offer in its own `combo` field; the plain offer's items and price are never changed by it.

## COMBO_BUYERS (fitted family, unseen seeds)

| arm | combo offers sent | negotiations with a combo | combos taken | take rate (per negotiation offered) | deals | deal rate | margin kept | revenue | profit | extra profit vs no combos [95% CI per negotiation] | violations | bad proofs | deadlocks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| OFF (no combos) | 0 | 0 | 0 | 0.0% | 783 | 0.746 | 0.724 | ₹3,226,251 | ₹1,215,085 | ₹+0 (₹+0.0 [+0.0, +0.0]) | 0 | 0 | 2 |
| A ComboPlanner | 4,321 | 638 | 17 | 2.7% | 783 | 0.746 | 0.723 | ₹3,251,696 | ₹1,224,484 | ₹+9,399 (₹+9.0 [+4.6, +14.0]) | 0 | 0 | 2 |
| B optimizer, min_ev ₹5 | 2,848 | 637 | 70 | 11.0% | 785 | 0.748 | 0.715 | ₹3,406,366 | ₹1,291,449 | ₹+76,364 (₹+72.7 [+54.3, +93.3]) | 0 | 0 | 2 |

B (min_ev ₹5) minus A, paired per negotiation: ₹+63.78 [+46.65, +82.89] per negotiation, ₹+66,965 in total. Deal rate 0.748 vs 0.746.

## COMBO_BUYERS_ALT (different buyer specification, never fitted)

| arm | combo offers sent | negotiations with a combo | combos taken | take rate (per negotiation offered) | deals | deal rate | margin kept | revenue | profit | extra profit vs no combos [95% CI per negotiation] | violations | bad proofs | deadlocks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| OFF (no combos) | 0 | 0 | 0 | 0.0% | 783 | 0.746 | 0.724 | ₹3,226,251 | ₹1,215,085 | ₹+0 (₹+0.0 [+0.0, +0.0]) | 0 | 0 | 2 |
| A ComboPlanner | 4,321 | 638 | 25 | 3.9% | 783 | 0.746 | 0.723 | ₹3,276,054 | ₹1,235,809 | ₹+20,724 (₹+19.7 [+11.3, +29.9]) | 0 | 0 | 2 |
| B optimizer, min_ev ₹5 | 2,832 | 637 | 44 | 6.9% | 787 | 0.750 | 0.719 | ₹3,343,727 | ₹1,265,756 | ₹+50,671 (₹+48.3 [+33.7, +64.2]) | 0 | 0 | 2 |

B (min_ev ₹5) minus A, paired per negotiation: ₹+28.52 [+16.88, +41.16] per negotiation, ₹+29,947 in total. Deal rate 0.750 vs 0.746.

## Primary negotiation untouched

Official personas that never read the `combo` field: 1,050 of 1,050 negotiations end with the identical deal and profit under A and B (the optimizer only changes the side offer).
