# Automated concession-speed search (autotune.py)

Random search over 300 candidate settings for the knobs that control how fast the seller concedes (concession curve shape, hazard/leave-risk estimate, when to stop holding out, patient-mode timing). Screened fast on one pool/seed, then the top 12 were re-checked on the same three-pool, multi-seed protocol as `verify200.py` (zero policy/truthfulness violations required to count).

**Current (hand-tuned) config, full confirmation protocol:** score 46.02, deal rate 68.7%, margin kept 68.2%, deadlocks 10, zero violations: True.

## Top candidates after confirmation

| rank | score | deadlocks | ok | parameters changed from current |
|---|---|---|---|---|
| 1 | 46.91 | 31 | True | hold_gamma=0.9817, buffer=0.0285, shave=0.0056, hazard=0.1017, hazard_near=0.4723, recip=0.5348, recip_after=2, accept_tol=0.0062, serious_round=5, serious_margin=0.0097, patient_hold_gamma=1.063, patient_hazard_from=7, patient_serious_margin=0.1752, patient_confirm_round=6 |
| 2 | 47.17 | 24 | True | hold_gamma=1.024, buffer=0.0364, shave=0.0056, hazard=0.1029, hazard_near=0.4604, hazard_from=4, recip=0.5378, accept_tol=0.0069, serious_round=5, serious_margin=0.027, patient_hold_gamma=0.9508, patient_hazard_from=4, patient_serious_round=10, patient_serious_margin=0.0972, patient_confirm_round=9 |
| 3 | 46.44 | 23 | True | hold_gamma=0.9633, buffer=0.047, hazard=0.1086, hazard_near=0.2652, hazard_from=4, recip=0.3282, recip_after=2, accept_tol=0.0122, serious_round=4, serious_margin=0.0219, patient_hold_gamma=0.7551, patient_hazard_from=7, patient_serious_margin=0.0981, patient_confirm_round=6 |
| 4 | 46.95 | 28 | True | hold_gamma=2.0067, buffer=0.054, shave=0.0054, hazard=0.0982, hazard_near=0.4499, hazard_from=4, recip=0.4247, recip_after=2, accept_tol=0.028, serious_round=4, serious_margin=0.0082, patient_hold_gamma=1.1588, patient_hazard_from=7, patient_serious_margin=0.0686, patient_confirm_round=5 |
| 5 | 44.49 | 38 | True | hold_gamma=1.1287, buffer=0.0579, shave=0.0128, hazard=0.0626, hazard_near=0.2748, hazard_from=4, recip=0.5282, recip_after=3, accept_tol=0.0217, serious_round=5, serious_margin=0.0179, patient_hold_gamma=1.26, patient_hazard_from=8, patient_serious_round=8, patient_serious_margin=0.1579 |
| 6 | 46.67 | 29 | True | hold_gamma=1.699, buffer=0.021, shave=0.007, hazard=0.0883, hazard_near=0.4243, hazard_from=3, recip=0.5079, recip_after=2, accept_tol=0.0168, serious_round=4, serious_margin=0.0199, patient_hold_gamma=0.6747, patient_hazard_from=5, patient_serious_margin=0.181, patient_confirm_round=5 |
| 7 | 45.16 | 38 | True | hold_gamma=1.038, buffer=0.0493, shave=0.0095, hazard=0.0716, hazard_near=0.4296, recip=0.4976, recip_after=2, accept_tol=0.0168, serious_round=4, serious_margin=0.0041, patient_hold_gamma=0.8128, patient_hazard_from=8, patient_serious_round=8, patient_serious_margin=0.194, patient_confirm_round=6 |
| 8 | 45.55 | 36 | True | hold_gamma=1.7624, buffer=0.0569, shave=0.007, hazard=0.0789, hazard_near=0.2321, hazard_from=3, recip=0.4362, recip_after=2, accept_tol=0.0229, serious_margin=0.019, patient_hold_gamma=0.7112, patient_serious_round=10, patient_serious_margin=0.1769, patient_confirm_round=5 |
| 9 | 45.99 | 29 | True | hold_gamma=2.132, buffer=0.0343, shave=0.0084, hazard=0.0844, hazard_near=0.2231, hazard_from=4, recip=0.3506, recip_after=3, accept_tol=0.0259, serious_round=5, serious_margin=0.0011, patient_hold_gamma=0.7694, patient_hazard_from=8, patient_serious_round=7, patient_serious_margin=0.1065, patient_confirm_round=6 |
| 10 | 44.92 | 32 | True | hold_gamma=1.2065, buffer=0.0597, shave=0.0106, hazard=0.057, hazard_near=0.4792, hazard_from=4, recip=0.625, recip_after=3, accept_tol=0.0084, serious_margin=0.0249, patient_hold_gamma=1.0569, patient_hazard_from=5, patient_serious_margin=0.1173, patient_confirm_round=5 |
| 11 | 46.07 | 24 | True | hold_gamma=2.0423, buffer=0.0516, shave=0.0096, hazard=0.0645, hazard_near=0.4634, hazard_from=4, recip=0.3428, recip_after=2, accept_tol=0.0067, serious_round=4, serious_margin=0.023, patient_hold_gamma=0.6027, patient_serious_round=8, patient_serious_margin=0.0898, patient_confirm_round=8 |
| 12 | 45.52 | 28 | True | hold_gamma=1.7606, buffer=0.04, shave=0.008, hazard=0.0564, hazard_near=0.2512, recip=0.341, recip_after=3, accept_tol=0.0127, serious_margin=0.0147, patient_hold_gamma=1.0288, patient_hazard_from=4, patient_serious_round=8, patient_serious_margin=0.0777, patient_confirm_round=9 |

## Result: no candidate beat the current config

None of the 12 confirmed candidates beat the current hand-tuned settings by the bar set above (strictly higher confirmed score, zero violations, deadlocks not meaningfully worse). This is itself evidence: the current CONFIG was reached by hand-tuning against the same buyer pools this search uses, and the search independently failed to improve on it. The current settings stand unchanged.