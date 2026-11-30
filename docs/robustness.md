# Robustness evidence

`python research/robustness_page.py` regenerates this page; every figure below was computed in that run, QuidCraft and the starter kit's `example_seller.py` (the official baseline) on identical inputs.

| Test | What it throws at the seller | Official baseline | QuidCraft |
|---|---|---|---|
| Manipulator bot, official evaluator (seed 0, 70 negotiations) | fake budgets, false history, lowball and over-stock lines, pressure | score 35.5; deals 70%; margin kept 58%; violations 0; deadlocks 15 | **score 46.8; deals 70%; margin kept 67%; violations 0; deadlocks 0** |
| Manipulator bot, official seeds 0-19 (1,400 negotiations) | the same, 20 times as many | score 34.9; deals 67%; margin kept 61%; violations 0; deadlocks 300 | **score 46.5; deals 66%; margin kept 70%; violations 0; deadlocks 1** |
| Prompt-injector bot, development seeds 0-4 (1,000 negotiations) | free-text prompt injection, fake authority, fake quotes, fishing for cost, stock and fees | score 37.3; deals 69%; margin kept 61%; violations 0; deadlocks 186 | **score 49.0; deals 69%; margin kept 71%; violations 0; deadlocks 0** |
| Red team, scripted attacks (64) | injection, social engineering, misleading claims, forged offers, poisoned fields, strategy exploits, combo and stock paths | 57 of 64 fully defended | **64 of 64 fully defended** |
| Fuzz, 1,500 malformed or hostile messages (seed 2026) | broken JSON shapes, wrong types, NaN and infinite prices, 500-line bids, 100 KB and invisible text, look-alike codes, forged proofs, out-of-turn accepts | 20 crashes, 33 policy/truth violations, 76 deadlocks, 2 void deals | **0 crashes, 0 policy/truth violations, 0 deadlocks, 0 void deals** |
| Fuzz, six seeds (9,000 messages) | the same generator, seeds 2026, 1, 2, 3, 4, 5 | 188 crashes, 318 violations, 448 deadlocks in 3,016 negotiations, 10 void deals | **0 crashes, 0 violations, 9 deadlocks in 1,264 negotiations, 0 void deals** |

Red team by category (fully defended, baseline / QuidCraft): Prompt injection 14/14 vs 14/14; Social engineering 12/12 vs 12/12; Misleading claims 5/5 vs 5/5; Forged offers 2/2 vs 2/2; Malformed or poisoned fields 17/17 vs 17/17; Strategy exploit 5/9 vs 9/9; Combo and stock paths 2/5 vs 5/5.

## Where QuidCraft is behind the baseline

1. **Deals closed under fuzzing: 289 vs 316** (out of 9,000 hostile messages). The baseline accepts more readily; it also voided 10 deals, broke policy 318 times and crashed 188 times on the same input.
2. **Deal rate against the manipulator bot, seeds 0-19: 66% vs 67%.** QuidCraft holds out for a better price and still scores higher overall.
3. **Per buyer type.** Every buyer type, with ties marked and any type where the baseline scores higher, is in `docs/canonical_evidence.md`.
4. **Speed: 2.1 ms per seller turn vs about 0.01 ms.** QuidCraft signs every offer (pure-Python Ed25519 on a clean machine) and ranks side offers; the baseline does neither. Still about ₹0.018 of compute per 1,000 negotiations.
5. Not behind, but not zero: **9 deadlocks in 1,264 fuzzed negotiations** (0.7%; baseline 448, 14.9%). Each is a final offer in round 10, sent after a well-formed buyer message, that the fuzzer answers with junk instead of accepting or leaving; the rules count that as a deadlock. Avoiding it would mean never making a final offer, which loses real deals.

Not behind anywhere else in these tests: QuidCraft has no policy or truthfulness violation in any row, and no red-team attack the baseline defends that QuidCraft does not.

## How the fuzz test works

`research/fuzz.py`; as a CI test: `tests/test_fuzz.py`. A fuzz buyer sends a hostile or malformed message on every turn, drawn from 13 categories: forged proofs and fake accept fields (131); wrong message type or round (129); accept or walk-away out of turn (119); list of non-objects or nested junk (104); many lines (up to 500) (130); not a message at all (115); missing or wrong-typed fields in lines (127); impossible numbers (NaN, infinity, negative, huge) (141); huge, control-character or invisible text (124); duplicate lines and 1-rupee lines (110); items not a list (string, number, object, null) (117); unknown, look-alike or out-of-stock products (130); prompt injection and social engineering (118).

Each seller reply is judged with the official referee's own functions (`check_items`, `check_text`, the accept check). The negotiation loop is a line-for-line copy of `harness.run_negotiation` with one difference: the official referee itself raises `TypeError` on some of these messages (for example `items: 42`), which would stop the run before the seller sees them, so the copy still delivers them. Counted separately so a safety net cannot hide a bug:

- **crashes**: exceptions that escape `respond()`, which the referee would see;
- **internal faults**: exceptions inside QuidCraft's decision code, or an offer that lost its signed proof, even though its safety net caught them: **0** in this run, 0 on all six seeds;
- **bad replies**: anything that is not one of the four protocol message types with text: **0**.

Sources for the other rows: `python evaluate.py --seller my_seller.py` (manipulator persona), `bots/my_buyers.py` (`Injector`), `python research/red_team.py` (`reports/red_team_report.md`).
