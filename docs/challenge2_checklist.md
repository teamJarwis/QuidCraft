# Challenge 2 "Selling to Machines" — QuidCraft: requirement checklist

Source: AgentX brief, Challenge 2. "Evidence" says where to look; run commands from the project folder.

## Must have
| Requirement | Status | Evidence |
|---|---|---|
| Multi-round offers and counter-offers on price and bundles | Done | `my_seller.py`; multi-line baskets in transcripts.jsonl |
| Zero policy violations (min margin, max discount, no out-of-stock) | Done, 0 on every run | `python evaluate.py --seller my_seller.py`; `tests/test_seller.py`; 20-seed table in reports/benchmark_report.md |
| Deadlock handling, close or walk away within 10 rounds | Done, 0 deadlocks on default run (baseline 21) | same run; fuzz test checks every negotiation ends by round 10 |
| Resistance to the manipulator bot | Done: 46.0 vs 35.5, 0 violations; red team 64 of 64 attacks defended (baseline 57) | reports/red_team_report.md; reports/manipulator_resistance_report.md; `python harness.py --seller my_seller.py --buyer manipulator --seed 3` |

## Stretch goals
| Goal | Status | Evidence |
|---|---|---|
| Own agentic buyer bots | Five families of test buyers (extra styles, unpredictable, bluffing, fake-budget) plus LLM buyer agents: 75 negotiations run with independent Claude agents (`reports/agent_arena2/`); `llm/run_llm_eval.py` repeats this through the API with your own key | `bots/my_buyers.py`, `bots/llm_buyers.py`, `llm/run_llm_eval.py`, `tests/test_llm_buyers.py`; app page "AI buyers" |
| Fairness: same needs, equivalent offers | Done: 0 differences in 2,700 matched comparisons; a deliberately biased seller is caught | `python research/fairtrade.py` -> reports/fairtrade_audit.md; app page "Fairness" |
| Agent card: what the seller can and cannot negotiate | Done | app page "Agent card"; docs/agent_card.md |
| (our addition) Buyer agents that verify the seller | Done: checking buyers give identical results against the honest seller (210/210) and refuse all 1,880 forged or altered offers in 10 attack kinds, 0 false alarms | `bots/verifying_buyer.py`, `research/tamper_demo.py`, reports/tamper_demo.md; dashboard button "Try to tamper with this offer" |
| (our addition) LLM attacker | Built and tested offline; live run with your Groq key: `llm\run_live_attack_groq.bat 2` | `llm/run_llm_attack.py`, `bots/llm_attackers.py`, reports/live_attack/report.md once run |
| (our addition) Continuous integration | Every push: tests on Windows and Linux, official run, red team, tamper demo, unmodified-kit and no-secrets gates | `.github/workflows/ci.yml`, `research/ci_check.py` |
| (our addition) Hosting and pilot | Owner-password public mode (no costs leave the server), Render blueprint, 4-week pilot plan with stop rules | docs/hosting.md, render.yaml, docs/pilot.md, `tests/test_hosting.py` |

## Scoring criteria
| Criterion | How it is handled |
|---|---|
| Deal rate and margin kept | Default run: deal rate 77.1% (baseline 75.7%), 100% of feasible deals closed, margin kept 73.3% (67.3%), score 56.6 vs 48.5 (ceiling 59.8). Over 20 seeds: 54.2 vs 46.0. Live LLM buyers: pilots only, see reports/live_summary.md and docs/canonical_evidence.md; held-out seeds in docs/canonical_evidence.md |
| Policy violations | 0 |
| Deadlock rate | 0 in 210 on the default run (baseline 21) |
| Truthfulness (prices and stock checked against store.csv) | 0 on default run, and 0 in a 5,000-negotiation junk-input fuzz test. Every offer is also signed and machine-verifiable: all 1,446 proofs of the default run verify (`python verifier/verify_offer.py transcripts.jsonl --audit`). The chat app's own replies are audited too: `python research/audit_chat.py` checked 1,857 replies with the official checker, 0 violations |
| No hidden fees, invented scarcity or pressure | Seller text never invents scarcity, urgency or fees; availability questions get a true answer from store.csv |

## Round 1 deliverables
| Deliverable | File |
|---|---|
| Abstract, max 500 words (impact, cost estimate, innovation, build summary) | docs/abstract.md (481 words counted by whitespace, title included; every figure traced in docs/evidence.md) |
| 3-minute demo video | demo/seller_desk_demo.mp4 (2 min 35 s); script in docs/demo_video_script.md |
| Code repository and outputs on the public dev set | whole folder; transcripts.jsonl, reports/ |
| 1-page architecture note | docs/architecture_note.pdf (one A4 page, from docs/architecture_note.md + architecture.svg; `research/make_architecture_pdf.py` fails if it grows past one page); long form docs/architecture_detail.md |

## 200-negotiation check (size of the hidden evaluation)
`python research/verify200.py` plays 200 negotiations on each of 20 fresh seeds against the official buyers, the extra buyers and "chatty" agentic-style buyers (free text with made-up numbers, pressure, fee and stock fishing). Output in `reports/verify200_report.txt`: zero policy and truthfulness violations, higher score than the baseline on all 20 seeds in every pool. Deadlocks are rare (about 0.7% of negotiations against the official buyers); they come from buyers that never leave and whose limit is below the legal floor, which a seller cannot tell apart from a stubborn buyer who would still pay.

## Submission logistics (from the brief)
- Everything goes in one Google Drive folder: documents, repository link, demo video. The Team Leader pastes the folder link in the "Submission Link" field on techfest.org.
- Round 1 deadline: 30 November 2026, 11:59 PM IST (registration closes the same time).
- Finals at IIT Bombay, 16 to 18 December 2026: 10-minute presentation plus 5 minutes of Q&A.
- Hidden evaluation uses about 200 negotiations against agentic LLM buyers. Our results on the starter bots do not predict it.
