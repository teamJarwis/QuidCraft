# Where every number comes from

One row per figure that the abstract, README, guide or architecture note quotes. Each has one command and one generated file.
The **canonical report** (`docs/canonical_evidence.md`, raw data `reports/evidence_manifest.json`) ties the benchmark figures to
the SHA-256 of `my_seller.py` and to the environment and commands that produced them. `python research/ci_check.py` re-runs the
gating checks. Any later change to `my_seller.py` changes its hash and requires `python research/frozen_evidence.py` again.

Seed sets, never mixed: **development seeds** (official 0-19, custom 0-9, and others used while tuning), **held-out seeds**
20001-20005 (chosen after the seller was frozen, run once, never tuned on). A reused seed is never called held out.

| Figure | Where | Command | Generated file |
|---|---|---|---|
| Seller code hash, environment, commands, per-seed tables, confidence intervals, test counts | canonical report | `python research/frozen_evidence.py` | `docs/canonical_evidence.md`, `reports/evidence_manifest.json` |
| Official score, deals, margin, violations, deadlocks (210 negotiations, seed 0) | canonical report section 2; `benchmark.json` | `python evaluate.py --seller my_seller.py` | `reports/official_my_seller_default_run.txt` |
| 20 development seeds; custom pool; held-out seeds | canonical report sections 3-4 | `python research/frozen_evidence.py` | `reports/evidence_manifest.json` |
| Per-buyer-type scores against the baseline | canonical report | same; `python research/pb.py 0 1 2 3` for chosen seeds | same |
| How every negotiation ended (deadlock and walk-away categories) | taxonomy report | `python research/deadlock_taxonomy.py 0 5` | `reports/deadlock_taxonomy.md` |
| Live LLM buyers | pilots and provenance, seller hash recorded per run | `llm\run_live_benchmark_groq.bat 12`, then `python research/live_summary.py` | `reports/live_summary.md`, `reports/model_arena.md` |
| Red team (64 scripted attacks) | red-team report | `python research/red_team.py` | `reports/red_team_report.md` |
| LLM attacker | offline scripted only; no live result claimed | `python -m unittest tests/test_llm_attack.py` | n/a |
| Store profit in rupees (official run; 20 seeds) | rupee report | `python research/rupee_impact.py` | `reports/rupee_impact.md` |
| Fuzz, 1,500 malformed or hostile messages (two suites) | robustness page | `python -m unittest tests.test_fuzz tests.test_sku_fuzz` | `docs/robustness.md` |
| Property-based invariant test (generated cases, seeds, failures, runtime) | property report | `python research/property_report.py 3000 700000` | `reports/property_tests.md` |
| Tamper demo (10 attack kinds) | tamper report | `python research/tamper_demo.py` | `reports/tamper_demo.md` |
| Proof-carrying offers: create, verify, tamper, receipt | demo report | `python research/v523/tamper_v2.py`, `python research/judge_proof_demo.py` | `reports/tamper_v2.md`, `reports/judge_proof_demo.md` |
| Buyer-side verifier interface (valid, tampered, replayed, stale catalogue, wrong key) | tests | `python -m unittest tests.test_buyer_verifier` | test output |
| Separate-process buyer: key rotation, revocation, replay across sessions, stale inventory, verification after the sale (12 steps) | demo report | `python research/proof_demo_separate_process.py` | `reports/proof_demo_separate_process.md` |
| Live LLM evidence with gates and confidence intervals | live evidence report | `llm
un_live_evidence.bat provider:model ...`, then `python research/live_evidence.py` | `reports/live_evidence.md` |
| Shape-shifter behaviours never tuned on (5 behaviours, fresh seeds) | shape-shifter report | `python research/shape_shifter_heldout.py` | `reports/shape_shifter_heldout.md` |
| Negotiation-intelligence experiments (each switch scored per buyer type) | experiments report | `python research/negotiation_experiments.py 40 5` | `reports/negotiation_experiments.md` |
| Signed offers and receipts in the official run verify | CI output | `python research/ci_check.py`; `python verifier/independent_verifier.py transcripts.jsonl` | CI output |
| Fairness audit (matched buyers get identical prices) | fairness report | `python research/fairtrade.py 300 11` | `reports/fairtrade_audit.md` |
| Inventory: 100 buyers for 10 units, duplicates, expiry, restart, one record per sale | tests | `python -m unittest tests.test_inventory_reservations tests.test_sale_records` | test output |
| Bundle and combo experiments (component ablations on development and published seeds) | reports | `python research/v523/bundle_eval.py HOLDOUT 5`, `python research/combo_eval.py` | `reports/bundle_eval_HOLDOUT.md`, `reports/combo_eval.md` |
| Opponent-model calibration (analysis tool, not used by the seller to decide) | report | `python research/v523/train_oi.py` | `reports/oi_calibration.md` |
| Latency, compute cost | latency report | `python research/measure_latency.py` | `reports/latency.md`, `reports/latency.json` |
| Capacity and cost scenarios (measured vs projected, labelled) | capacity doc | arithmetic on the latency report | `docs/capacity_scenarios.md` |
| Shadow dry run (recorded live negotiations re-verified) | report | `python research/shadow_dry_run.py` | `reports/shadow_dry_run.md` |
| Message formats (text-only prices, totals, odd codes, out-of-stock requests) | report | `python research/v523/format_eval.py 200` | `reports/message_formats.md` |
| Tests: discovered, executed, passed, failed, skipped, timed out | canonical report section 5 | `python -m unittest discover -s tests` | CI output |
