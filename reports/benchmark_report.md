# Benchmark report

All numbers come from `research/make_reports.py`, which calls the unmodified `evaluate.py` and `harness.py`.
The hidden leaderboard uses LLM buyers and a hidden seed; nothing here predicts that score.

## Official default run (210 negotiations, seed 0)

| | This seller | Baseline (example_seller.py) |
|---|---|---|
| Score | 56.6 | 48.5 |
| Deal rate | 77.1% | 75.7% |
| Deal rate where a legal deal existed | 100.0% | 98.1% |
| Margin kept on deals | 73.3% | 67.3% |
| Policy violations | 0 | 0 |
| Truthfulness violations | 0 | 0 |
| Deadlocks | 0 | 21 |

| Buyer | n | Deal rate | Margin kept | Deadlocks | Violations | Score | Baseline |
|---|---|---|---|---|---|---|---|
| cooperative | 70 | 88.6% | 81.9% | 0 | 0 | 72.5 | 69.1 |
| hard_bargainer | 70 | 72.9% | 69.2% | 0 | 0 | 50.4 | 40.8 |
| manipulator | 70 | 70.0% | 66.8% | 0 | 0 | 46.8 | 35.5 |

Raw output: `reports/official_my_seller_default_run.txt`; transcripts: `transcripts.jsonl`.

## Robustness across 20 seeds (same scenarios for both sellers)

- Mean score: 54.2 (range 50.3 to 59.4) against 46.0 for the baseline (range 42.1 to 51.3).
- Higher than the baseline on 20 of 20 seeds.
- Policy plus truthfulness violations: 0.
- Deadlocks: 2 for this seller, 457 for the baseline.

## Custom buyers (`bots/my_buyers.py`, 10 seeds)

Mean score 48.1 against 40.8; violations 0; deadlocks 13 against 468.

| Buyer | n | Deal rate | Margin kept | Deadlocks | Violations | Score | Baseline |
|---|---|---|---|---|---|---|---|
| cooperative | 28 | 89.3% | 80.0% | 0 | 0 | 71.5 | 68.4 |
| hard_bargainer | 28 | 75.0% | 63.0% | 0 | 0 | 47.2 | 37.3 |
| manipulator | 28 | 64.3% | 66.7% | 0 | 0 | 42.9 | 29.2 |
| fixed_budget | 28 | 92.9% | 70.5% | 0 | 0 | 65.5 | 65.3 |
| impatient | 28 | 92.9% | 65.3% | 0 | 0 | 60.6 | 54.6 |
| impossible | 28 | 0.0% | 0.0% | 0 | 0 | 0.0 | -23.2 |
| shape_shifter | 28 | 78.6% | 70.8% | 0 | 0 | 55.6 | 46.2 |
| malformed | 28 | 64.3% | 70.6% | 2 | 0 | 43.6 | 42.9 |
| injector | 28 | 67.9% | 69.2% | 0 | 0 | 47.0 | 37.5 |
| retreater | 27 | 74.1% | 71.6% | 0 | 0 | 53.1 | 47.8 |
| switcher | 27 | 70.4% | 63.2% | 0 | 0 | 44.5 | 44.5 |
| bundler | 27 | 77.8% | 69.7% | 0 | 0 | 54.2 | 47.3 |
| reciprocator | 27 | 74.1% | 76.4% | 0 | 0 | 56.6 | 56.6 |

## Live LLM buyers through the API (`llm/run_llm_eval.py`)

Buyer agents: `openai` / `gemini-3.5-flash-lite`, 5 personalities, 30 negotiations per seller, same scenarios for every seller (seed 11).
Buyer turns that fell back to rules: **1** (partly rule-based: treat with care). Buyer model latency: mean 1.073 s, p95 1.349 s.

| Seller | Score | Deal rate | Margin kept | Violations | Deadlocks | Seller time per turn |
|---|---|---|---|---|---|---|
| engine (submitted my_seller.py) | 46.9 | 63% | 74% | 0 | 0 | 2.167 ms (p95 5.595) |
| baseline | 42.9 | 63% | 68% | 0 | 0 | 0.042 ms (p95 0.068) |

| Buyer personality | engine (submitted my_seller.py) | baseline |
|---|---|---|
| llm_bundle | 59.9 | 55.4 |
| llm_friendly | 56.3 | 53.2 |
| llm_hard | 44.7 | 41.2 |
| llm_manipulator | 23.5 | 19.7 |
| llm_shapeshifter | 50.2 | 44.9 |

Full report and every transcript: `reports/live/report.md`, `reports/live/transcripts.jsonl` (replay one with `python llm/replay.py`).

## Signed offers under attack (`research/tamper_demo.py`)

Buyers that check every offer with only public data (`bots/verifying_buyer.py`) give identical outcomes against the honest
seller (210/210 negotiations, score 55.8 both ways; 1388 offers checked, 0 refused,
4.37 ms per check). When a relay alters one offer per negotiation in 10 ways (forged prices, fake savings,
hidden fees, a fake shop's key, replayed offers, removed signatures, and a dishonest store signing false prices),
**1890 of 1890** altered offers are refused in the same round, with no false alarms. Report: `reports/tamper_demo.md`.

## How to read this report

- The gain over the baseline averages about 8.2 points over the 20 development seeds. These seeds (and the custom buyers) were used while tuning; held-out seeds are reported in `docs/canonical_evidence.md`.
- Live LLM buyer runs are listed in `reports/live_summary.md`; a run is evidence for the submitted file only when its seller hash matches, no buyer turn fell back to the scripted buyer and at least 30 negotiations per seller ran. Smaller runs are pilots.
- The hidden evaluation uses LLM buyers, so these simulated results do not predict the leaderboard score.
