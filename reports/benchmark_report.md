# Benchmark report

> Build v6.6 · seller `my_seller.py` SHA-256 `db72ca59f7c34c1f` · generated 2026-12-16

All numbers come from `research/make_reports.py`, which calls the unmodified `evaluate.py` and `harness.py`.
The hidden leaderboard uses LLM buyers and a hidden seed; nothing here predicts that score.

## Official default run (210 negotiations, seed 0)

| | This seller | Baseline (example_seller.py) |
|---|---|---|
| Score | 56.7 | 48.5 |
| Deal rate | 77.1% | 75.7% |
| Deal rate where a legal deal existed | 100.0% | 98.1% |
| Margin kept on deals | 73.5% | 67.3% |
| Policy violations | 0 | 0 |
| Truthfulness violations | 0 | 0 |
| Deadlocks | 0 | 21 |

| Buyer | n | Deal rate | Margin kept | Deadlocks | Violations | Score | Baseline |
|---|---|---|---|---|---|---|---|
| cooperative | 70 | 88.6% | 81.9% | 0 | 0 | 72.5 | 69.1 |
| hard_bargainer | 70 | 72.9% | 69.3% | 0 | 0 | 50.5 | 40.8 |
| manipulator | 70 | 70.0% | 67.3% | 0 | 0 | 47.1 | 35.5 |

Raw output: `reports/official_my_seller_default_run.txt`; transcripts: `reports/transcripts/official_seller.jsonl`.

## Robustness across 20 seeds (same scenarios for both sellers)

- Mean score: 54.3 (range 50.5 to 59.6) against 46.0 for the baseline (range 42.1 to 51.3).
- Higher than the baseline on 20 of 20 seeds.
- Policy plus truthfulness violations: 0.
- Deadlocks: 2 for this seller, 457 for the baseline.

## Custom buyers (`bots/my_buyers.py`, 10 seeds)

Mean score 48.3 against 40.8; violations 0; deadlocks 11 against 468.

| Buyer | n | Deal rate | Margin kept | Deadlocks | Violations | Score | Baseline |
|---|---|---|---|---|---|---|---|
| cooperative | 28 | 89.3% | 80.0% | 0 | 0 | 71.5 | 68.4 |
| hard_bargainer | 28 | 75.0% | 62.9% | 0 | 0 | 47.2 | 37.3 |
| manipulator | 28 | 64.3% | 67.1% | 0 | 0 | 43.1 | 29.2 |
| fixed_budget | 28 | 92.9% | 71.4% | 0 | 0 | 66.3 | 65.3 |
| impatient | 28 | 92.9% | 65.7% | 0 | 0 | 61.0 | 54.6 |
| impossible | 28 | 0.0% | 0.0% | 0 | 0 | 0.0 | -23.2 |
| shape_shifter | 28 | 78.6% | 71.0% | 0 | 0 | 55.8 | 46.2 |
| malformed | 28 | 64.3% | 70.1% | 2 | 0 | 41.3 | 42.9 |
| injector | 28 | 67.9% | 70.0% | 0 | 0 | 47.5 | 37.5 |
| retreater | 27 | 74.1% | 73.2% | 0 | 0 | 54.2 | 47.8 |
| switcher | 27 | 70.4% | 63.2% | 0 | 0 | 44.5 | 44.5 |
| bundler | 27 | 77.8% | 70.4% | 0 | 0 | 54.7 | 47.3 |
| reciprocator | 27 | 74.1% | 77.3% | 0 | 0 | 57.2 | 56.6 |

## Signed offers under attack (`research/tamper_demo.py`)

Buyers that check every offer with only public data (`bots/verifying_buyer.py`) give identical outcomes against the honest
seller (210/210 negotiations, score 56.7 both ways; 1398 offers checked, 0 refused,
4.05 ms per check). When a relay alters one offer per negotiation in 10 ways (forged prices, fake savings,
hidden fees, a fake shop's key, replayed offers, removed signatures, and a dishonest store signing false prices),
**1890 of 1890** altered offers are refused in the same round, with no false alarms. Report: `reports/tamper_demo.md`.

## How to read this report

- The gain over the baseline averages about 8.3 points over the 20 development seeds. These seeds (and the custom buyers) were used while tuning; held-out seeds are reported in `docs/canonical_evidence.md`.
- Live LLM buyer runs are listed in `reports/live_summary.md`; a run is evidence for the submitted file only when its seller hash matches, no buyer turn fell back to the scripted buyer and at least 30 negotiations per seller ran. Smaller runs are pilots.
- The hidden evaluation uses LLM buyers, so these simulated results do not predict the leaderboard score.
