# QuidCraft: how to run everything

Every command runs from the project folder (the one containing `my_seller.py`). Windows commands use `python` and
backslashes; on macOS/Linux use `python3` and forward slashes.

## 1. Environment

* **Python 3.9 or newer.** The seller, the live desk, the verifier, the inventory service and every test use the
  standard library only: **nothing to install**.
* **Optional:** `cryptography` makes signing faster (faster per seller turn (not re-timed for this version)); signatures are byte-identical either way, and nothing requires it.
* **Optional:** `numpy` and `matplotlib`, only to *re-fit* the opponent-intelligence and bundle models
  (`research/v523/train_*.py`). The fitted coefficients are already embedded in `my_seller.py`.
  `pip install numpy matplotlib`
* No GPU. No API key, except for the optional live LLM-buyer arena (section 6).

Check: `python --version` and `python -c "import sqlite3; print(sqlite3.sqlite_version)"`.

## 2. Start the application (live desk and dashboard)

```
python app/server.py
```
Open http://127.0.0.1:9090. Options (environment variables): `PORT` (default 9090), `HOST` (`0.0.0.0` on a cloud
host), `DESK_OWNER_KEY` (owner password for costs, margins and reset on a public host), `STORE_SIGNING_KEY` (64 hex
characters; without it offers are signed with the public demo key, which proves integrity, not identity).
Stock lives in `data/inventory.db` (SQLite) with a mirror in `data/inventory.json`; deleting the mirror resets the store.

## 3. Official benchmark (unmodified starter-kit evaluator)

```
python evaluate.py --seller my_seller.py
```
Prints QuidCraft and the official baseline on the same 210 negotiations. Judge-facing comparison with 20 seeds,
held-out difficult buyers and all six buyer families (about 2 minutes on 2 cores):
```
python research/frozen_evidence.py         ->  docs/canonical_evidence.md, reports/evidence_manifest.json
```

## 4. Unit tests and the CI gate

```
python -m unittest discover -s tests       (all tests, about 1-2 minutes)
python research/ci_check.py                (kit files unmodified, official score, proofs, latency, no secrets)
```

## 5. Robustness, fairness, proofs, inventory

```
python research/red_team.py                -> reports/red_team_report.md     (scripted attacks, ours vs baseline)
python research/fairtrade.py 300 11        -> reports/fairtrade_audit.md     (matched-buyer fairness + negative control)
python research/v523/tamper_v2.py          -> reports/tamper_v2.md           (proof-carrying offers, tamper demonstration)
python research/tamper_demo.py             -> reports/tamper_demo.md         (1,880 forged offers vs the verifier)
python -m unittest tests.test_inventory_reservations -v                    (100 buyers vs 10 units, 100 vs 1, duplicate
                                                                            commits, expiry, restart, 4 OS processes)
python research/v523/bundle_eval.py HOLDOUT 5  -> reports/bundle_eval_HOLDOUT.md (matched bundle experiment)
```

Verify the signed offers in any evaluator log, independently of the seller:
```
python evaluate.py --seller my_seller.py --no-baseline --log run.jsonl
python verifier/independent_verifier.py run.jsonl
python verifier/verify_offer.py run.jsonl                 (the original, schema-1 verifier: still passes)
```

## 6. Live LLM-buyer arena (spends API credits on YOUR key only)

**All families in one command** (current seller; gpt-oss, Qwen, ALLaM on one free Groq key; 200 negotiations per
seller per family; resumable across days):
```
set GROQ_API_KEY=...
llm\run_all_families.bat                  (or: sh llm/run_all_families.sh)
```
It ends by refreshing `reports/model_arena.md` and `reports/live_calibration.md`. Send back the `reports\live_arena_*`
folders to have the figures folded into the documents.

One family at a time:

One model family per command; both sellers play the same scenarios (seed 11, five personalities, 40 each):
```
set GROQ_API_KEY=...                                  (Windows; macOS/Linux: export GROQ_API_KEY=...)
llm\run_model_arena.bat qwen/qwen3.8-27b              (or: sh llm/run_model_arena.sh qwen/qwen3.8-27b)
llm\run_model_arena.bat openai/gpt-oss-120b 40 reports\live_arena_gptoss_current
python research/v523/model_arena.py                   -> reports/model_arena.md
```
List the models your key can use first (Groq renames models):
```
python -c "import os,json,urllib.request as u;r=u.Request('https://api.groq.com/openai/v1/models',headers={'Authorization':'Bearer '+os.environ['GROQ_API_KEY'],'User-Agent':'quidcraft'});print('\n'.join(sorted(m['id'] for m in json.load(u.urlopen(r))['data'])))"
```
A run counts only if its report says "Buyer turns that fell back to the rule-based buyer: **0**". Interrupted runs
resume where they stopped when you repeat the same command. Other providers: `set LLM_PROVIDER=openai` (or
`anthropic`) with that provider's key. Offline rehearsal (no key, no network, never counted):
`python -m unittest tests.test_model_arena tests.test_live_pipeline`.

## 7. Basket reconciliation, opening strategy, live calibration, message formats

```
python research/v523/format_eval.py 200        -> reports/message_formats.md (text-only prices, totals, odd codes, out of stock)
python research/v523/reconcile_eval.py HOLDOUT   -> reports/basket_reconciliation_HOLDOUT.md
python research/v523/ablation.py HOLDOUT --base-default opening='{"opening":"conservative"}'   (opening strategy on/off)
python research/v523/live_calibration.py         -> reports/live_calibration.md  (re-run after every live arena run)
python -m unittest tests.test_judge_upgrades -v
```

## 8. Re-fit the models (optional)

```
python research/v523/train_oi.py           -> reports/oi_calibration.md, reports/oi_reliability.png, OI_MODEL in research/opponent_model.py
python research/v523/train_bundle.py       -> reports/bundle_model.md, BUNDLE_MODEL in my_seller.py
python research/v523/ablation.py DEV name='{"oi_final_rescue": true}'     (paired comparison against the previous strategy)
```
Seed sets: development seeds (official 0-19, custom 0-9, TRAIN 3000-3009, DEV 4001-4005, HOLDOUT 101-105) were used while
tuning; held-out seeds 20001-20005 are run once on the frozen file by `research/frozen_evidence.py`. Keep them separate if you
change anything.

## 9. Build the submission archive

```
python research/make_submission.py
```
