# Bundle intelligence in the competition seller

`python research/combo_eval.py`: 1050 negotiations per run (5 seeds x 210), the same scenarios for both runs.
Buyers: the official personas, wrapped so that about half of them want an add-on and value it at 50-90% of its
list price; they take a combo only when it leaves them at least as well off (`bots/combo_buyers.py`). These are
our modelling assumptions, not the hidden buyers: the official run itself is unchanged by combos (56.6 either way),
because the official bots never read the `combo` field.

| | Combo off | Combo on |
|---|---|---|
| Deals | 761 | 763 |
| Store profit, total | ₹1,181,172 | ₹1,272,169 |
| Revenue, total | ₹3,091,557 | ₹3,311,999 |
| Policy or truth violations | 0 | 0 |
| Negotiations where a combo was offered | 0 | 638 |
| Combos taken | 0 | 79 |
| Mean official score (`evaluate.score_one`) | 52.6 | 58.9 |

Profit change with combos on: **₹+90,997** (+7.7%). Every combo carried its own signed proof; 0 failed `verify_offer.check_combo`. Matched negotiation by negotiation: 84 earned more with combos on, 0 earned less.

| Buyer | Combos taken | Profit off | Profit on |
|---|---|---|---|
| cooperative | 4 | ₹481,441 | ₹487,040 |
| hard_bargainer | 37 | ₹347,242 | ₹392,398 |
| manipulator | 38 | ₹352,489 | ₹392,731 |

Note: `score_one` measures profit against the items the buyer first asked for, so a taken combo can count
for more than a full-price sale of those items. The profit rows are the plain business measure.
