# QuidCraft: how to run everything

Every command runs from the project folder (the one containing `my_seller.py`). Windows commands use `python` and
backslashes; on macOS/Linux use `python3` and forward slashes.

## 1. Environment

* **Python 3.9 or newer.** The seller, the live desk, the verifier, the inventory service and every test use the
  standard library only: **nothing to install**.
* **Optional:** `cryptography` makes signing faster (faster per seller turn (not re-timed for this version)); signatures are byte-identical either way, and nothing requires it.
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
On Windows, double-click `START_SERVER.bat`. In the web app, **Talk to QuidCraft** (or Alt+J) opens voice mode: use Chrome or
Edge and allow the microphone; you can talk over it to interrupt, and typing works too.
For a live jury test, double-click `START_JUDGE_MODE.bat` instead: it opens the server to the local network and shows the
judge board (`/judge`) with a QR code. Connect the laptop and the judges' phones to the same Wi-Fi or phone hotspot and
allow Python through the Windows firewall when asked. Phones get the buyer's view only; the owner password printed in the
window is needed for owner pages. *Reset the board* works only from the laptop itself (or with the owner password). The *Seller's reasoning* panel (floor,
offer, forecast, last steps of the latest judge's negotiation) also appears only on the laptop, so present from it.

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
python research/tamper_demo.py             -> reports/tamper_demo.md         (1,880 forged offers vs the verifier)
python -m unittest tests.test_inventory_reservations -v                    (100 buyers vs 10 units, 100 vs 1, duplicate
                                                                            commits, expiry, restart, 4 OS processes)
```

Verify the signed offers in any evaluator log, independently of the seller:
```
python evaluate.py --seller my_seller.py --no-baseline --log run.jsonl
python verifier/independent_verifier.py run.jsonl
python verifier/verify_offer.py run.jsonl                 (the original, schema-1 verifier: still passes)
```

## 6. Live LLM-buyer arena (spends API credits on YOUR key only)


Both sellers play the same scenarios (seed 11, five personalities, 24 each):
```
set GROQ_API_KEY=...                                  (Windows; macOS/Linux: export GROQ_API_KEY=...)
llm\run_live_benchmark_groq.bat 24
```
List the models your key can use first (Groq renames models):
```
python -c "import os,json,urllib.request as u;r=u.Request('https://api.groq.com/openai/v1/models',headers={'Authorization':'Bearer '+os.environ['GROQ_API_KEY'],'User-Agent':'quidcraft'});print('\n'.join(sorted(m['id'] for m in json.load(u.urlopen(r))['data'])))"
```
A run counts only if its report says "Buyer turns that fell back to the rule-based buyer: **0**". Interrupted runs
resume where they stopped when you repeat the same command. Other providers: `set LLM_PROVIDER=openai` (or
`anthropic`) with that provider's key. Offline rehearsal (no key, no network, never counted):
`python -m unittest tests.test_live_pipeline`.

## 7. Basket reconciliation, opening strategy, live calibration, message formats

```
python -m unittest tests.test_judge_upgrades -v
```

## 8. Re-fit the models (optional)

```
```
Seed sets: development seeds (official 0-19, custom 0-9, TRAIN 3000-3009, DEV 4001-4005, HOLDOUT 101-105) were used while
tuning; held-out seeds 20001-20005 are run once on the frozen file by `research/frozen_evidence.py`. Keep them separate if you
change anything.

## 9. Build the submission archive

```
```
