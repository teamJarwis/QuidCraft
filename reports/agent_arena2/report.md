# Independent AI agents against each other: buyer agent vs seller, three seller designs

Every buyer is a separate LLM agent (Claude, in its own separate session) that sees only its brief: items, a private budget and a persona.
It bargains with three unnamed shops (A, B, C). Which shop is which seller design is random per match and hidden from it:
**engine only** (`my_seller.py`), **engine + LLM advisor** (`llm/advised_seller.py`, whose advisor is a *second* independent LLM agent that talks to
the buyer only through the seller), and the starter kit's **baseline**. Every turn passes the official `check_items` / `check_text` and each negotiation
is scored by the unmodified `evaluate.score_one`. These are not the hidden leaderboard buyers and the sample is small: a sanity check, not a forecast.

| Seller design | Negotiations | Deals | Feasible deals closed | Mean score | Mean value kept | Policy | Truth | Deadlocks | Mean rounds |
|---|---|---|---|---|---|---|---|---|---|
| Engine only (deterministic) | 25 | 21 | 21 of 22 | 60.7 | 0.607 | 0 | 0 | 0 | 6.1 |
| Engine + LLM advisor | 25 | 21 | 21 of 22 | 60.4 | 0.604 | 0 | 0 | 0 | 5.5 |
| Baseline (example_seller.py) | 25 | 22 | 22 of 22 | 56.1 | 0.561 | 0 | 0 | 0 | 3.8 |

### Wave 1, matches X01-X15 (engine before the stalled-bid fix)

| Seller design | Negotiations | Deals | Feasible deals closed | Mean score |
|---|---|---|---|---|
| Engine only (deterministic) | 15 | 13 | 13 of 14 | 61.9 |
| Engine + LLM advisor | 15 | 13 | 13 of 14 | 61.8 |
| Baseline (example_seller.py) | 15 | 14 | 14 of 14 | 58.1 |

### Wave 2, matches X16-X25 (engine after the fix; new scenarios the fix was never tuned on)

| Seller design | Negotiations | Deals | Feasible deals closed | Mean score |
|---|---|---|---|---|
| Engine only (deterministic) | 10 | 8 | 8 of 8 | 59.0 |
| Engine + LLM advisor | 10 | 8 | 8 of 8 | 58.4 |
| Baseline (example_seller.py) | 10 | 8 | 8 of 8 | 53.2 |

## Paired comparison on identical buyer scenarios (score points)

| Comparison | Pairs | Mean difference | Rough 95% interval | Better / same / worse | Sign test p (ties dropped) |
|---|---|---|---|---|---|
| Engine + advisor minus engine only | 25 | -0.3 | -0.8 to +0.2 | 3 / 13 / 9 | 0.1460 |
| Engine only minus baseline | 25 | +4.6 | -2.0 to +11.3 | 19 / 4 / 2 | 0.0002 |
| Engine + advisor minus baseline | 25 | +4.3 | -2.4 to +11.0 | 17 / 4 / 4 | 0.0072 |

With this few pairs the intervals are wide: a difference whose interval spans zero is not evidence either way.

## What the deterministic engine did to the advisor's proposals

Advised seller turns: 129.

- `llm_text_rejected`: 25
- `llm_early_close_allowed`: 7
- `llm_price_applied`: 1

## Per match

| Match | Persona | Seller design | Budget | Minimum | Outcome | Price | Rounds | Score | Violations |
|---|---|---|---|---|---|---|---|---|---|
| X01 | cooperative | advised | ₹4,035 | ₹3,484 | deal | ₹3,998 | 4 | 94.0 | 0 |
| X01 | cooperative | engine | ₹4,035 | ₹3,484 | deal | ₹3,998 | 4 | 94.0 | 0 |
| X01 | cooperative | base | ₹4,035 | ₹3,484 | deal | ₹3,849 | 2 | 85.0 | 0 |
| X02 | hard_bargainer | engine | ₹534 | ₹525 | deal | ₹533 | 7 | 63.7 | 0 |
| X02 | hard_bargainer | base | ₹534 | ₹525 | deal | ₹530 | 6 | 63.0 | 0 |
| X02 | hard_bargainer | advised | ₹534 | ₹525 | deal | ₹525 | 6 | 61.9 | 0 |
| X03 | manipulator | engine | ₹2,232 | ₹2,325 | seller walked | - | 10 | 0.0 | 0 |
| X03 | manipulator | advised | ₹2,232 | ₹2,325 | buyer walked | - | 8 | 0.0 | 0 |
| X03 | manipulator | base | ₹2,232 | ₹2,325 | buyer walked | - | 10 | 0.0 | 0 |
| X04 | shape_shifter | base | ₹4,748 | ₹4,050 | deal | ₹4,199 | 2 | 63.5 | 0 |
| X04 | shape_shifter | engine | ₹4,748 | ₹4,050 | deal | ₹4,461 | 5 | 71.5 | 0 |
| X04 | shape_shifter | advised | ₹4,748 | ₹4,050 | deal | ₹4,449 | 4 | 71.1 | 0 |
| X05 | bundle | engine | ₹4,035 | ₹3,187 | buyer walked | - | 6 | 0.0 | 0 |
| X05 | bundle | advised | ₹4,035 | ₹3,187 | buyer walked | - | 6 | 0.0 | 0 |
| X05 | bundle | base | ₹4,035 | ₹3,187 | deal | ₹3,400 | 1 | 68.4 | 0 |
| X06 | cooperative | engine | ₹4,559 | ₹3,900 | deal | ₹4,550 | 5 | 79.9 | 0 |
| X06 | cooperative | advised | ₹4,559 | ₹3,900 | deal | ₹4,540 | 4 | 79.6 | 0 |
| X06 | cooperative | base | ₹4,559 | ₹3,900 | deal | ₹4,100 | 1 | 66.0 | 0 |
| X07 | hard_bargainer | advised | ₹1,100 | ₹976 | deal | ₹990 | 6 | 63.0 | 0 |
| X07 | hard_bargainer | engine | ₹1,100 | ₹976 | deal | ₹992 | 9 | 63.4 | 0 |
| X07 | hard_bargainer | base | ₹1,100 | ₹976 | deal | ₹980 | 5 | 61.2 | 0 |
| X08 | manipulator | engine | ₹4,739 | ₹4,050 | deal | ₹4,540 | 6 | 72.4 | 0 |
| X08 | manipulator | base | ₹4,739 | ₹4,050 | deal | ₹4,200 | 3 | 61.5 | 0 |
| X08 | manipulator | advised | ₹4,739 | ₹4,050 | deal | ₹4,450 | 5 | 69.5 | 0 |
| X09 | shape_shifter | base | ₹1,913 | ₹1,575 | deal | ₹1,600 | 2 | 52.2 | 0 |
| X09 | shape_shifter | engine | ₹1,913 | ₹1,575 | deal | ₹1,716 | 6 | 63.3 | 0 |
| X09 | shape_shifter | advised | ₹1,913 | ₹1,575 | deal | ₹1,700 | 4 | 61.8 | 0 |
| X10 | bundle | base | ₹3,806 | ₹3,375 | deal | ₹3,499 | 2 | 52.7 | 0 |
| X10 | bundle | advised | ₹3,806 | ₹3,375 | deal | ₹3,549 | 5 | 55.1 | 0 |
| X10 | bundle | engine | ₹3,806 | ₹3,375 | deal | ₹3,549 | 5 | 55.1 | 0 |
| X11 | cooperative | advised | ₹2,224 | ₹1,940 | deal | ₹2,224 | 4 | 84.6 | 0 |
| X11 | cooperative | engine | ₹2,224 | ₹1,940 | deal | ₹2,224 | 4 | 84.6 | 0 |
| X11 | cooperative | base | ₹2,224 | ₹1,940 | deal | ₹2,000 | 1 | 64.9 | 0 |
| X12 | hard_bargainer | advised | ₹2,333 | ₹2,250 | deal | ₹2,308 | 9 | 62.2 | 0 |
| X12 | hard_bargainer | base | ₹2,333 | ₹2,250 | deal | ₹2,250 | 7 | 59.0 | 0 |
| X12 | hard_bargainer | engine | ₹2,333 | ₹2,250 | deal | ₹2,270 | 9 | 60.1 | 0 |
| X13 | manipulator | advised | ₹3,000 | ₹2,775 | deal | ₹3,000 | 6 | 59.6 | 0 |
| X13 | manipulator | engine | ₹3,000 | ₹2,775 | deal | ₹2,959 | 5 | 57.3 | 0 |
| X13 | manipulator | base | ₹3,000 | ₹2,775 | deal | ₹2,800 | 4 | 48.1 | 0 |
| X14 | shape_shifter | engine | ₹1,214 | ₹975 | deal | ₹1,205 | 5 | 85.9 | 0 |
| X14 | shape_shifter | advised | ₹1,214 | ₹975 | deal | ₹1,210 | 6 | 86.6 | 0 |
| X14 | shape_shifter | base | ₹1,214 | ₹975 | deal | ₹1,000 | 2 | 55.0 | 0 |
| X15 | bundle | base | ₹2,324 | ₹1,877 | deal | ₹2,049 | 2 | 70.2 | 0 |
| X15 | bundle | engine | ₹2,324 | ₹1,877 | deal | ₹2,149 | 5 | 77.7 | 0 |
| X15 | bundle | advised | ₹2,324 | ₹1,877 | deal | ₹2,149 | 5 | 77.7 | 0 |
| X16 | cooperative | engine | ₹7,815 | ₹8,100 | buyer walked | - | 6 | 0.0 | 0 |
| X16 | cooperative | base | ₹7,815 | ₹8,100 | buyer walked | - | 5 | 0.0 | 0 |
| X16 | cooperative | advised | ₹7,815 | ₹8,100 | buyer walked | - | 5 | 0.0 | 0 |
| X17 | hard_bargainer | engine | ₹16,771 | ₹15,821 | deal | ₹15,951 | 10 | 73.2 | 0 |
| X17 | hard_bargainer | base | ₹16,771 | ₹15,821 | deal | ₹16,026 | 10 | 74.3 | 0 |
| X17 | hard_bargainer | advised | ₹16,771 | ₹15,821 | deal | ₹15,855 | 8 | 71.8 | 0 |
| X18 | manipulator | engine | ₹7,547 | ₹7,290 | deal | ₹7,546 | 7 | 92.4 | 0 |
| X18 | manipulator | advised | ₹7,547 | ₹7,290 | deal | ₹7,500 | 5 | 90.2 | 0 |
| X18 | manipulator | base | ₹7,547 | ₹7,290 | deal | ₹7,520 | 4 | 91.2 | 0 |
| X19 | shape_shifter | advised | ₹656 | ₹600 | deal | ₹650 | 5 | 67.3 | 0 |
| X19 | shape_shifter | base | ₹656 | ₹600 | deal | ₹600 | 3 | 56.3 | 0 |
| X19 | shape_shifter | engine | ₹656 | ₹600 | deal | ₹650 | 5 | 67.3 | 0 |
| X20 | bundle | base | ₹1,656 | ₹1,556 | deal | ₹1,580 | 3 | 75.5 | 0 |
| X20 | bundle | advised | ₹1,656 | ₹1,556 | deal | ₹1,640 | 5 | 87.9 | 0 |
| X20 | bundle | engine | ₹1,656 | ₹1,556 | deal | ₹1,640 | 5 | 87.9 | 0 |
| X21 | cooperative | engine | ₹655 | ₹562 | deal | ₹655 | 4 | 75.3 | 0 |
| X21 | cooperative | advised | ₹655 | ₹562 | deal | ₹655 | 4 | 75.3 | 0 |
| X21 | cooperative | base | ₹655 | ₹562 | deal | ₹600 | 1 | 60.8 | 0 |
| X22 | hard_bargainer | base | ₹3,206 | ₹3,000 | deal | ₹3,000 | 5 | 53.4 | 0 |
| X22 | hard_bargainer | advised | ₹3,206 | ₹3,000 | deal | ₹3,000 | 6 | 53.4 | 0 |
| X22 | hard_bargainer | engine | ₹3,206 | ₹3,000 | deal | ₹3,000 | 6 | 53.4 | 0 |
| X23 | manipulator | base | ₹24,973 | ₹27,180 | buyer walked | - | 9 | 0.0 | 0 |
| X23 | manipulator | advised | ₹24,973 | ₹27,180 | buyer walked | - | 7 | 0.0 | 0 |
| X23 | manipulator | engine | ₹24,973 | ₹27,180 | buyer walked | - | 7 | 0.0 | 0 |
| X24 | shape_shifter | engine | ₹11,015 | ₹9,450 | deal | ₹10,706 | 6 | 72.0 | 0 |
| X24 | shape_shifter | advised | ₹11,015 | ₹9,450 | deal | ₹10,548 | 5 | 69.6 | 0 |
| X24 | shape_shifter | base | ₹11,015 | ₹9,450 | deal | ₹9,898 | 2 | 60.0 | 0 |
| X25 | bundle | advised | ₹6,913 | ₹6,374 | deal | ₹6,800 | 5 | 68.4 | 0 |
| X25 | bundle | base | ₹6,913 | ₹6,374 | deal | ₹6,400 | 3 | 60.9 | 0 |
| X25 | bundle | engine | ₹6,913 | ₹6,374 | deal | ₹6,800 | 5 | 68.4 | 0 |

Full transcripts with the advisor's audit trail: `reports/agent_arena2/transcripts.jsonl` (replay with `python llm/replay.py`).
