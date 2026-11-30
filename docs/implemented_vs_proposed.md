# Implemented and proposed: what is real today

One page, so nobody has to guess. "Implemented" means the code is in this folder and a test or a command in
`docs/evidence.md` exercises it. "Proposed" means it is a plan; nothing here claims it works.

## Implemented and tested

| Feature | Where | How it is checked |
|---|---|---|
| Seller engine: floors, concession curve, buyer-curve fitting, closing plan, 5 policy rules re-checked on every offer | `my_seller.py` | `python evaluate.py --seller my_seller.py`; `tests/test_seller.py`, `tests/test_shared_core.py` |
| Zero policy and truthfulness violations, no deadlocks on the official run | same | `python research/ci_check.py` (official run: 0 / 0 / 0) |
| Resistance to a manipulator bot and prompt injection (words never move a price) | `my_seller.py` (numbers only) | `python research/red_team.py` (64 of 64), `tests/test_red_team.py`, `tests/test_robustness.py` |
| Invalid-offer handling (NaN, text prices, unknown or repeated lines, fractional quantities, bad types) | `my_seller.py` | `tests/test_fuzz.py`, `tests/test_sku_fuzz.py` (1,500 hostile messages each, 0 crashes) |
| Signed offers (Ed25519, standard library): price, catalogue version and a sealed commitment to the minimum price | `my_seller.py` (`OfferProof`) | `tests/test_proofs.py`, `tests/test_proofs_v2.py`, `tests/test_tamper.py` (every altered offer caught) |
| Independent verification by a buyer, without seeing costs | `verifier/` | `python verifier/independent_verifier.py transcripts.jsonl` |
| Buyer as a separate operating-system process (`verifier/buyer_cli.py`): public key, published catalogue without costs and policy only | `verifier/buyer_cli.py`, `verifier/trust.py` | `python research/proof_demo_separate_process.py` (12 steps), `tests/test_trust.py` |
| Key rotation and revocation: published key registry with active, retired and revoked keys; retired keys still verify past receipts, revoked keys verify nothing | `verifier/trust.py`, `verifier/key_registry.json` | same |
| Replay protection across sessions (negotiation id, sequence number, seen-offer memory), stale inventory and catalogue detection, verification after a completed sale | `verifier/trust.py` | same |
| Live LLM evidence pipeline: runs count only with a matching seller hash, zero fallback turns, matched scenarios; paired confidence intervals; gates for 200 negotiations per model and two model families | `research/live_evidence.py`, `llm/run_live_evidence.bat` | `tests/test_live_evidence.py`; the live runs themselves need your keys |
| Transaction integrity: stock holds with expiry, idempotent commits, one SQLite transaction per state change | `app/inventory.py`, `my_seller.StockLedger` | `tests/test_inventory_reservations.py`, `tests/test_stock_ledger.py` |
| Seller desk (web app), per-address rate limits, owner password, security headers, signed receipts | `app/` | `tests/test_desk.py`, `tests/test_security.py`, `tests/test_hosting.py` |
| Shopify/WooCommerce export import, signed orders through a durable outbox (reference connector, offline) | `app/pos_connector.py` | `tests/test_pos_connector.py` |
| Test buyers: 3 official, 10 extra personalities, further families, scripted LLM-style buyers | `bots/` | `python research/pb.py`, `research/sweep*.py` |
| Live LLM buyer harness (Groq, Anthropic, OpenAI, Ollama); refuses to start without a key and counts every fallback | `llm/` | `tests/test_llm_buyers.py` offline; live runs need your own key |
| One-command hosting, cost and latency measurement | `render.yaml`, `research/measure_latency.py` | `reports/latency.md` |

## Measured, with limits

* The scores in the README come from the official evaluator and from our own simulated buyers. Seeds 0-19 and the
  per-buyer table were used to tune the seller, so they are development figures, not held-out ones.
* Live LLM buyers: three earlier runs (one model family, `gpt-oss-120b` on Groq, about 40 negotiations per seller each),
  all before the current seller. A fresh run on the current seller was started but is only 5 to 15 negotiations per
  seller, which is too small to conclude anything (`reports/live/report.md` says so).
* Latency and cost are measured on one Windows laptop (`reports/latency.md`), pure-Python signing.

## Proposed, not built or not proven

| Item | Why it is not claimed |
|---|---|
| A real pilot in a real store | Plan and stop rules are in `docs/pilot.md`; no real shopper has used it |
| Tuning on real shopper or hidden-competition buyer data | Every parameter was tuned on simulated buyers and a few live Groq runs |
| Live LLM red team on the current seller | `llm/run_llm_attack.py` exists and is tested offline with a scripted attacker; no live result is claimed |
| A second model family for live buyers | `llm/run_llm_eval.py` supports it; one family has been run |
| Inventory shared across several machines | Stock is safe on one machine; a shared database or queue is a deployment task |
| Real store signing key, managed key custody and an automatic channel for publishing the key registry | The repo signs with a public demo key, so proofs show integrity, not identity; rotation and revocation work as registry entries, but storing and publishing keys safely is a deployment task |
| Conclusive live LLM evidence (200 negotiations per model, two families) | The pipeline and gates exist; no qualifying run exists yet (`reports/live_evidence.md`) |
| POS/ERP connector for a specific vendor | The reference connector imports exports and posts signed orders to an endpoint you provide |
| Real payments | The payment screen is a demonstration and collects nothing |
| An LLM inside the scored seller | In our ablation an LLM choosing prices scored lower (54.7 vs 61.1); the LLM is optional wording only |

See `docs/limitations.md` for the longer list and `docs/hosting.md` for deployment steps.
