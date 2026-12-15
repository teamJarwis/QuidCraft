# QuidCraft: seller agent

Techfest 2026-27 AgentX, Challenge 2 ("Selling to Machines"). Divy Dixit, VIT Vellore.

| Look here | What it is |
|---|---|
| **`my_seller.py`** | **The submission.** One Python 3.9+ file, standard library only, official `Seller(store, policy)` interface. No API key, no installs. |
| **`docs/architecture_note.pdf`** | **The one-page note** (source: `docs/architecture_note.md`). |
| `docs/abstract.md` | Abstract, under 500 words. |
| `docs/canonical_evidence.md` | Every benchmark figure with the SHA-256 of `my_seller.py`, seeds, commands and test counts. |
| `docs/robustness.md` | Manipulator bot, red team and fuzz test in one table, and where QuidCraft is behind the baseline. |
| `docs/evidence.md` | The command and file behind every number. |
| `docs/negotiation_intelligence.md` | What the seller estimates about a buyer, how it handles shape-shifters, and which experiments were kept or dropped. |
| `docs/invariants_and_security_matrix.md` | Trusted vs untrusted data, invariants checked before every offer, security regression matrix. |
| `docs/implemented_vs_proposed.md` | One page: what is built and tested, what is measured with limits, what is only proposed. |
| `docs/cost_and_feasibility.md` | Cost estimates, scale, deployment (`docs/hosting.md`, `render.yaml`). |

## Run it

Requirements: Python 3.9 or newer. Nothing to install (standard library only). Run every command from this folder.

```
python evaluate.py --seller my_seller.py       # official evaluator, unmodified (on Windows: python research/run_official_windows.py . --seller my_seller.py)
python -m unittest discover -s tests           # 400 tests, offline
python app/server.py                           # the seller desk (web app) on http://127.0.0.1:9090
```

**Voice mode.** In the web app, press **Talk to QuidCraft** (or Alt+J) for a hands-free, Siri-style conversation with a
talking orb and live captions. *Shop* negotiates by voice through the same engine as the chat. *Co-founder* briefs the
owner from live data (deals, profit, stock), proposes one action at a time and does it when you say yes. It uses the
browser's own speech (Chrome, Edge or Safari for the microphone); you can always type instead (`app/static/jarvis.js`).

**Try to break it (judge mode).** Double-click `START_JUDGE_MODE.bat` (or `HOST=0.0.0.0 python app/server.py` and open
`/judge`). The big screen shows a QR code; judges on the same Wi-Fi or hotspot scan it and negotiate on their phones as
buyers (no costs, margins or owner pages). Every message is checked with the official referee's own rules, and the board
counts attempts, deals, policy breaks and pressure, scarcity or hidden fees (`app/judge.html`, `tests/test_judge_mode.py`).
On the laptop only, a *Seller's reasoning* panel under the counters shows the latest judge's offer, bid, lowest legal
price, the predicted buyer behaviour and the engine's last steps; phones asking for it get a refusal.

**Proof you can see.** On any offer, *Deal details* → *Try to tamper with this offer* alters a copy of the signed offer
and runs the buyer's verifier on it; *Try all 10 forgeries* runs every forgery and shows how many were caught, with the
price before and after each change.

## Results

Official evaluator: **56.7 vs 48.5** for the starter kit's baseline. 0 policy and 0 truthfulness violations, 0 deadlocks
(baseline 21). On five held-out seeds (run once after the code was frozen) the official pool scored 55.7 vs 47.9 and a
13-buyer-type pool 49.0 vs 41.6, ahead on every seed; two buyer types tie the baseline. Five shape-shifting behaviours the seller was never tuned on: ahead on all five (`reports/shape_shifter_heldout.md`). 64 of 64 red-team attacks defended
(baseline 57). Every figure, the code hash and the commands are in `docs/canonical_evidence.md`; where QuidCraft is level with
or behind the baseline, and what is only proposed, is in `docs/implemented_vs_proposed.md` and `docs/limitations.md`.

## Everything else

`docs/guide.md` is the full guide: every command, the dashboard (`python app/server.py`), the live LLM buyer agents
(`llm/agent_arena.py`), the verifier, and the full results table. Also: `docs/architecture.md`,
`docs/benchmark_full.md`, `docs/security_report.md`, `docs/run_instructions.md`.

## Repository map

| Folder or file | Contents |
|---|---|
| `my_seller.py` | The submission (one file; `docs/code_map.md` maps its classes and line ranges). |
| `harness.py`, `evaluate.py`, `buyers.py`, `example_seller.py`, `store.csv`, `policy.json` | Official starter kit, unmodified (`research/ci_check.py` checks this). |
| `app/` | Seller desk web app, inventory service, POS connector. |
| `bots/` | Our own test buyers (rule-based, and scripted LLM-style). |
| `llm/` | Live LLM buyer and attacker harnesses (need your own API key; off by default). |
| `verifier/` | Independent verifier for signed offers. |
| `research/` | Benchmarks, ablations, red team, latency, report generators. |
| `tests/` | 400 offline tests. |
| `reports/`, `benchmark.json`, `transcripts*.jsonl` | Generated outputs (see below). |
| `docs/` | Architecture note (one page, PDF and source), abstract, guides, evidence. |

## Reproduce the benchmark

```
python evaluate.py --seller my_seller.py        # official score, seed 0
python research/make_reports.py                 # benchmark.json, reports/, transcripts (about 3 minutes)
python research/make_docs.py                    # reports/benchmark_report.md from benchmark.json
python research/rupee_impact.py                 # reports/rupee_impact.json and .md
python research/measure_latency.py              # reports/latency.json and .md
python research/red_team.py                     # reports/red_team_report.md
python research/frozen_evidence.py              # canonical evidence report with code hash (about 25 minutes)
python research/property_report.py 3000 700000  # property-based invariant test
python research/shape_shifter_heldout.py     # five unseen shape-shifting behaviours
python research/ci_check.py                     # all release gates in one command
python research/pb.py 0 1 2 3                   # per-buyer scores against the baseline, chosen seeds
```

Scenarios are seeded, so the scores are the same on every machine; only the timings change.
Live LLM runs (`llm/run_live_benchmark_groq.bat`) vary with the model and need your own key; the launchers ask for it with
the typing hidden, and it is never written to disk.
