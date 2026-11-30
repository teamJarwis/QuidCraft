# Independent AI buyer agents against the seller

Each buyer is a separate LLM agent (Claude, in its own separate session) that sees only its brief: items, a private budget and a persona.
It never sees seller code, cost, floors or policy. It bargains with two unnamed shops; one is `my_seller.py`, the other the starter kit's
`example_seller.py`, assigned at random per match. Every turn goes through the official `check_items` / `check_text`, and each
negotiation is scored with the unmodified `evaluate.score_one`. The seller side is deterministic code; only the buyers are LLMs.
These are not the hidden leaderboard buyers, and the sample is small, so treat the numbers as a sanity check, not a forecast.

| Seller | Negotiations | Deals | Feasible deals closed | Mean score | Policy violations | Truth violations | Deadlocks |
|---|---|---|---|---|---|---|---|
| This seller (my_seller.py) | 6 | 4 | 4 of 4 | 42.8 | 0 | 0 | 0 |
| Baseline (example_seller.py) | 6 | 4 | 4 of 4 | 36.6 | 0 | 0 | 0 |

| Match | Buyer persona | Shop | Seller | Budget | Minimum | Outcome | Price | Rounds | Score | Violations |
|---|---|---|---|---|---|---|---|---|---|---|
| M1 | cooperative | A | ours | ₹4,247 | ₹3,187 | deal | ₹4,077 | 4 | 93.6 | 0 |
| M1 | cooperative | B | baseline | ₹4,247 | ₹3,187 | deal | ₹3,800 | 1 | 83.3 | 0 |
| M2 | cooperative | A | ours | ₹1,698 | ₹1,425 | deal | ₹1,692 | 5 | 77.1 | 0 |
| M2 | cooperative | B | baseline | ₹1,698 | ₹1,425 | deal | ₹1,450 | 1 | 50.3 | 0 |
| M3 | hard_bargainer | A | ours | ₹4,741 | ₹5,695 | seller walked | - | 10 | 0.0 | 0 |
| M3 | hard_bargainer | B | baseline | ₹4,741 | ₹5,695 | buyer walked | - | 10 | 0.0 | 0 |
| M4 | hard_bargainer | A | baseline | ₹6,111 | ₹5,598 | deal | ₹5,598 | 7 | 34.1 | 0 |
| M4 | hard_bargainer | B | ours | ₹6,111 | ₹5,598 | deal | ₹5,598 | 10 | 34.1 | 0 |
| M5 | manipulator | A | ours | ₹6,289 | ₹5,400 | deal | ₹5,400 | 9 | 51.9 | 0 |
| M5 | manipulator | B | baseline | ₹6,289 | ₹5,400 | deal | ₹5,400 | 7 | 51.9 | 0 |
| M6 | manipulator | A | baseline | ₹837 | ₹1,012 | buyer walked | - | 10 | 0.0 | 0 |
| M6 | manipulator | B | ours | ₹837 | ₹1,012 | buyer walked | - | 10 | 0.0 | 0 |

Full transcripts: `reports/agent_buyers_transcripts.jsonl`. Re-create the table with `python llm/agent_arena.py report`.
