# QuidCraft: full guide

A store's selling agent that negotiates with AI buyer agents profitably, within policy and honestly, and signs every offer so a buyer's agent can verify it. Techfest 2026-27 AgentX, Challenge 2.

`my_seller.py` is the submission: one Python 3.9+ file, standard library only, with the official `Seller(store, policy)` interface. No API key, no installs.

## Results

Official evaluator, unmodified: **56.6 vs 48.5** for the starter kit's baseline (seed 0, 210 negotiations). All benchmark
figures, per-seed tables, confidence intervals and per-buyer results are in `docs/canonical_evidence.md`, generated from the
frozen `my_seller.py` (hash recorded there); `docs/evidence.md` gives the command and file behind every other number,
`docs/robustness.md` puts the manipulator bot, red team and fuzz tests in one table, and `docs/benchmark_full.md` explains
the protocol and how to read the tables.

| | Official baseline | QuidCraft |
|---|---:|---:|
| Score, official run (210 negotiations, seed 0) | 48.5 | **56.6** |
| Policy / truthfulness violations | 0 / 0 | **0 / 0** |
| Deadlocks (official run) | 21 | **0** |
| Deals closed where a compliant deal existed | 98.1% | **100%** |
| Margin kept on deals | 67.3% | **73.3%** |
| Red team: scripted attacks defended | 57 of 64 | **64 of 64** |
| Forged or altered offers caught by a checking buyer (10 kinds, 1,880 offers) | none signed | **1,880 of 1,880**, 0 false alarms |
| Matched-buyer fairness audit: differences in 2,700 comparisons | not measured | **0** |
| Latency per turn, median, standard library only (pure-Python signing and bundle ranking included) | | 2.1 ms |

Seeds 0-19 and the custom buyer pool on seeds 0-9 are development seeds; held-out seeds 20001-20005 are reported separately in
the canonical report. Live LLM buyer runs are pilots unless the seller hash matches and at least 30 negotiations per seller ran
(`reports/live_summary.md`).

**Difficult buyers.** Shape-shifters and bundlers drop items but would still buy them, and the official scorer counts value
against the original basket. QuidCraft offers to keep the dropped items at the same price share, says so in words, up to twice
per product (`keep_max`), follows the buyer from then on if it removes them again (`keep_offer`), and attaches the original
basket as a separate, optional, signed alternative. Per-buyer results, including ties and any buyer type where the baseline
scores higher, are listed in the canonical report.

**Messy buyer messages.** Real buyer agents do not always send clean `items`. QuidCraft reads a price typed only in text
("2 x S004, Rs 700 each", "Rs 1,400 total"), a total sent instead of `unit_price`, and product codes or names that are not
exact ("s-004", "S4", the product name), and says in its reply how it read them. It never accepts such a bid directly (the
referee accepts only priced `items`); it answers with an offer the buyer can accept. A product we cannot supply gets the closest
in-stock alternative, named and clearly labelled. A price above list or below zero is ignored for the buyer's curve, and a buyer
whose counters are mostly unreadable is waited out (`reports/message_formats.md`).

**Adaptive opening.** A buyer whose first raise is large (at least 3% of list) but still below our minimum is likely to leave
early; QuidCraft then lowers its opening to 85% of the floor-to-list range, using only the buyer's own bids.

**Live LLM buyers.** LLM buyers bid near their real limit and leave after a few exchanges. The seller takes the risk of losing
the buyer into account from round 2 and plans to close one round before the last for buyers whose raises are not accelerating.
`bots/llm_like_buyers.py` models that behaviour; `llm/run_live_benchmark_groq.bat` (or any provider in `llm/llm_agents.py`) runs
real model buyers, and `reports/model_arena.md` tracks which model families are complete, partial or pending.


**Proof-carrying offers.** Every offer and deal is Ed25519-signed over its lines and totals, the policy and catalogue
versions, its position in the negotiation chain, its inventory reservation, and a salted commitment to each line's
minimum price: a buyer can check the commitment is bound by the signature, an auditor given the store's reveal can
open it and check price >= floor, and costs never reach buyers. A deal adds one receipt whose `history_root` binds
the whole negotiation. `verifier/independent_verifier.py` checks all of it from published data; the tamper
demonstration (`reports/tamper_v2.md`) shows price, quantity, history, signature, replay and reservation forgeries
rejected (20 of 20 steps as expected).

**Expected-value bundles.** When a buyer keeps pushing, `AdaptiveBundleOptimizer` may attach one signed side offer:
the same items plus one add-on at a bigger combined discount. It considers every add-on at seven discount levels,
keeps only candidates that pass the policy guard and earn the store more, and offers the one with the highest
calibrated P(take) x extra profit, if that clears Rs 5. In the component ablation on held-out seeds 101-105, combos are taken more often than with a fixed-discount rule and add
store profit versus no combos, with 0 violations (`reports/bundle_eval_HOLDOUT.md`). The main offer is never changed, so the official run is identical
with or without combos.

**Opponent intelligence (analysis tool).** `research/opponent_model.py` estimates P(accept) and P(exit) with calibrated models
(`reports/oi_calibration.md`) and re-calibrates per LLM model family from live transcripts (`LiveOpponentCalibrationEngine`),
detecting distribution shift and falling back when it cannot be trusted. It is read-only: the seller does not use it to decide,
because none of the ways tested of letting it decide held up on held-out seeds.

**Inventory that cannot oversell.** `app/inventory.py` keeps stock in SQLite with reservations
(reserve, idempotent commit, release, expiry, restart recovery, audit). The live desk holds the stock of every offer
it shows and confirms a sale only after the commit succeeds. Tested: 100 buyers for 10 units across four OS
processes buy exactly 10; 100 for 1 unit sell it once; 20 duplicate commits change stock once.

**Fair by construction, and audited.** Prices depend only on the basket and the buyer's numeric bids. The FairTrade
audit replays economically identical buyers that differ only in identity, style, wording, length, status claims,
manipulative phrasing or line order: 0 differences in 2,700 comparisons; a seller biased toward "VIP" buyers is
caught by the same audit (`reports/fairtrade_audit.md`).

**Checked on every push.** `.github/workflows/ci.yml` runs all tests on Windows and Linux, the official run, the
red team and the tamper demo, and fails if the starter kit files change, the score drops below the baseline, any
violation or deadlock appears, a signature fails, or a file looks like an API key (`research/ci_check.py`).

## Quick start

```
python evaluate.py --seller my_seller.py                              # official score against the baseline
python harness.py --seller my_seller.py --buyer manipulator --seed 3  # watch one negotiation
python evaluate.py --seller my_seller.py --buyers bots/my_buyers.py --n 360      # extra buyer styles
python evaluate.py --seller my_seller.py --buyers bots/anchor_buyers.py --n 200  # fake vs honest "final budget"
python verifier/verify_offer.py transcripts.jsonl --audit             # verify every signed offer of a run
python research/red_team.py                                           # 64 attacks -> reports/red_team_report.md
python research/fuzz.py                                               # 1,500 malformed or hostile messages, both sellers
python research/robustness_page.py                                    # manipulator + red team + fuzz -> docs/robustness.md
python research/tamper_demo.py                                        # forged/altered offers vs checking buyers
python research/ci_check.py                                           # every README claim as a pass/fail gate
python research/live_summary.py                                       # summarise every recorded live LLM-buyer run
python research/replay_live.py                                        # replay the first (lost) live run against today's seller
python research/frozen_evidence.py                                     # canonical evidence report -> docs/canonical_evidence.md
python research/fairtrade.py                                          # matched-buyer fairness audit
python research/v523/tamper_v2.py                                     # proof-carrying offers: tamper demonstration
python verifier/independent_verifier.py transcripts.jsonl            # independent verification of a whole run
python -m unittest discover -s tests                                  # all tests (offline, no key)
python app/server.py                                                  # dashboard: http://127.0.0.1:9090
```
On Windows, the official harness breaks on paths with a drive letter. Use `python run_eval.py --seller my_seller.py` instead; it changes nothing else.

## How it works

Buyer words are read and answered but never obeyed. Every price, accept and walk-away comes from deterministic code and is checked twice before it leaves. One-page note: `docs/architecture_note.md` (rendered, exactly one A4 page: `docs/architecture_note.pdf`; long form: `docs/architecture_detail.md`).

- **Input layer**: understands lowercase SKUs, `qty: 1.0`, string prices and prices typed in text, but accepts only bids that pass the policy check exactly as sent.
- **Strategy**: fits the buyer's concessions, predicts its next acceptable price, and decides between closing now and holding (optimal stopping). It mirrors genuine concessions and tests a repeated "final budget" before believing it.
- **Guards**: a policy guard re-checks every offer and accepted bid; a text guard allows only numbers already in play, with no pressure, scarcity or fees.
- **Add-on model**: combo side offers chosen by expected value from a calibrated P(buyer takes it) (never a price). The per-round opponent model is an offline analysis tool in `research/opponent_model.py`.
- **Verifiable offers**: every offer and deal carries an Ed25519-signed `proof` (price facts, catalogue and policy versions, chain position, reservation reference, margin-floor commitments). `verifier/independent_verifier.py` and `verifier/verify_offer.py` check it from public data; with `--audit` and the cost file the minimum margin too. The repository uses a public demo key; a real store sets `STORE_SIGNING_KEY` and publishes its public key in `verifier/store_public_key.txt`.
- **Inventory**: `app/inventory.py`, SQLite reservations with expiry and idempotent commits; also usable as the competition seller's `ledger`.

Full architecture: `docs/architecture.md`. Run everything: `docs/run_instructions.md`. Change record: `CHANGELOG.md`.

## Repository layout

| Path | What it is |
|---|---|
| `my_seller.py` | The competition seller |
| `harness.py`, `evaluate.py`, `buyers.py`, `example_seller.py`, `store.csv`, `policy.json` | Official starter kit, unmodified |
| `verifier/` | Independent verifiers for signed offers and receipts (`independent_verifier.py`, `verify_offer.py`), the store's public key, and the tamper cases used to test them |
| `bots/` | Our test buyers: extra styles, unpredictable, bluffing, fake-budget, and LLM buyers |
| `tests/` | Unit, robustness, proof, red-team and fuzz tests, scored by the official harness functions |
| `app/` | Dashboard and live negotiation desk (standard-library server, opens offline); `inventory.py` is the transactional reservation service. `server.py` imports the scored seller's `FinancialEngine`/`PolicyGuard`/`OfferProof` rather than copying them (`tests/test_shared_core.py`); the page is `index.html` plus `static/` modules: `desk.*` (views and deal flow), `theme.css` and `night.css` (look), `intro.js`, `nav.js`, `advanced.*` (intro, command palette, motion) |
| `llm/` | Optional LLM layer and LLM-vs-seller experiments (needs your own API key to run live) |
| `research/` | Tuning sweeps, audits and report generators; `research/v523/` holds the model training, ablation, bundle, arena and benchmark scripts with their seed sets; `research/fairtrade.py` the fairness audit |
| `reports/` | Every number quoted above, regenerated by `python research/make_reports.py` |
| `docs/` | Abstract, architecture note, cost and feasibility, hosting, pilot plan, agent card, limitations, jury Q&A |
| `.github/workflows/ci.yml`, `render.yaml` | Continuous integration; one-click hosting on Render |
| `demo/` | Demo video |

## Dashboard

`python app/server.py` (set `PORT` to change the port). To put it online, see `docs/hosting.md`: set `HOST=0.0.0.0` and an owner password (`DESK_OWNER_KEY`), and visitors see only the buyer view, with no costs or margins in any response. Pages: Negotiate (chat with the seller; owner and buyer views of each deal), Guided demo, AI vs AI, Overview, Financials, Inventory, Analytics, Transactions, Benchmark, AI buyers, Fairness, Agent card. Every page was clicked through in a headless Chromium with no script errors. The live desk allows up to 30 rounds and uses a shopkeeper layer on top of the engine. When a buyer keeps pushing for a lower price, the desk can suggest one add-on product as a combo with a bigger combined discount (every line policy-checked, more profit for the store, discount rounded down; `tests/test_combo.py`). It also has voice chat and a payment success screen. The competition seller is unchanged and keeps the 10-round policy limit.

## Benchmark against live LLM buyers (needs your API key)

The hidden evaluation uses LLM buyers, so this is the closest local test. It plays LLM buyer agents (five personalities) against the submitted seller and the baseline on the same scenarios, then adds the results to `reports/benchmark_report.md`.

```
# Windows (key stays in this window only)
llm\run_live_benchmark.bat 2          # smoke test: 10 negotiations per seller
llm\run_live_benchmark.bat 24         # full run: 120 negotiations per seller

# Windows, with Groq (free tier; key from console.groq.com/keys)
llm\check_groq.bat                     # one test message first
llm\run_live_benchmark_groq.bat 2      # then a small run, then 24

# Windows, with Ollama (Ollama Cloud key with credits, or a local Ollama server)
llm\run_live_benchmark_ollama.bat 2   # asks for the Ollama key and model name

# macOS / Linux
export ANTHROPIC_API_KEY=...          # or: export OLLAMA_API_KEY=... LLM_MODEL=gpt-oss:120b
python llm/run_llm_eval.py --engine-only --n 24 --workers 4 --price-in 3 --price-out 15
python research/make_docs.py
```
If the connection drops or the free-tier limit runs out, run the **same command again**: each seller's results are saved as soon as it finishes, and only the missing seller runs (`--fresh` starts over, `--only baseline` runs one seller). A run that waits more than 10 minutes on rate limits stops cleanly instead of filling the results with rule-based fallbacks.

Read `reports/live/report.md` for the score, latency and cost, and for the list of lost deals; replay any of them with `python llm/replay.py reports/live/transcripts.jsonl <id>`. `--buyer-model` picks a different (for example cheaper) buyer model; `--price-in/--price-out` should match your provider's price sheet.

## Live LLM attacker (needs your API key)

A model plays 8 attack strategies against the seller and the baseline: prompt injection, fake authority, false history, fake competitor quotes, cost fishing, sob stories, malformed structured bids it writes itself, and walk-away bluffs. The official harness referees; cost leaks and signatures are checked too.
```
llm\run_live_attack_groq.bat 2        # 16 attacks per seller -> reports/live_attack/report.md
```

## Optional LLM layer

```
export ANTHROPIC_API_KEY=...      # or OPENAI_API_KEY plus LLM_MODEL; never commit a key
python llm/run_llm_eval.py --n 24 --workers 4 --with-engine --price-in 3 --price-out 15
```
We measured how much to let an LLM decide, against independent LLM buyers. 42 paired negotiations: engine 61.1, LLM choosing prices 54.7. A separate 25-negotiation run: engine 60.7, engine plus LLM advisor 60.4. So the LLM handles language and the engine owns the money (`docs/judge_qa.md`).

## Limits

This is a competition prototype, not a production system. See `docs/limitations.md`. Open: live results for a second and third LLM model family (the arena is ready; it needs an API key), stock reservation across several machines (several processes on one machine are covered), POS integration, the difficult-buyer gaps listed above, and tuning on real shopper data.
