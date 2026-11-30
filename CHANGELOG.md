# Release notes

This file describes what the submitted build contains. It does not compare builds; every benchmark figure is in
`docs/canonical_evidence.md`, with the code hash it was produced from.

## Seller (`my_seller.py`, one file, standard library only)

* **Deterministic financial core.** Floors, margins, discount cap and stock are computed from `store.csv` and `policy.json`;
  `PolicyGuard` re-checks every outgoing offer and every accepted bid; a failed check falls back to a safe reply.
* **Strategy.** Opening, concession and closing are numbers-only: the buyer's bids are fitted to a concession curve, the seller
  plans when to close, holds against buyers that bluff, and reciprocates when a buyer moves.
* **Damaged input.** A price above list or below zero is kept out of the buyer's curve; a counter with a fractional quantity or a
  missing or unknown line is read for its price only and is never accepted; a buyer whose counters are mostly unreadable is
  waited out and gets a last-round offer at our minimum when its own bids point there.
* **Buyers that change the basket.** The seller follows the buyer's new basket, offers a removed item back (at most twice, in
  words) and attaches the original basket as a signed optional alternative.
* **Add-ons.** A signed side offer with one extra product, ranked by expected value.
* **Signed offers.** Every offer, deal and receipt carries an Ed25519 proof (price, catalogue and policy version, a sealed
  commitment to the minimum price, hash link to the previous proof). The published demonstration key proves integrity, not identity.
* **Wording.** Varied, supportable sentences; a text guard checks every sentence against the numbers we may state.

## Desk (`app/`)

Web app for the store owner and buyers: negotiation chat with voice input, signed offer cards, owner dashboard, transactions,
agent-vs-agent view, fairness audit, guided demo. gzip and cacheable static files, per-address rate limits, owner password,
security headers, SQLite stock with reservations, signed orders through a durable outbox (`app/pos_connector.py`).

## Verification and evidence

* `verifier/trust.py`, `verifier/buyer_cli.py`, `verifier/key_registry.json`: the buyer as a separate process with a published key registry (rotation, revocation), replay protection across sessions, stale-inventory checks and verification after a sale.
* `research/live_evidence.py`, `llm/run_live_evidence.bat|.sh`: live LLM evidence with seller-hash, fallback and scenario gates and paired confidence intervals.
* `verifier/`: independent verifiers (`independent_verifier.py`, `verify_offer.py`) and a one-call buyer interface
  (`buyer_api.verify_offer`) that returns structured failure reasons and checks sequence (replay) and catalogue version (stale).
* `research/frozen_evidence.py`: runs the official evaluator and the benchmark blocks and writes the canonical evidence report with
  the code hash; `research/property_report.py`: property-based invariant test; `research/deadlock_taxonomy.py`: how every
  negotiation ended; `research/red_team.py`: 64 scripted attacks; `research/measure_latency.py`: latency and compute cost.
* `llm/`: live LLM buyer and attacker harnesses (Groq, Anthropic, OpenAI, Ollama); they record the seller hash, count every
  fallback turn and refuse to start without a key.

## Packaging

`Dockerfile`, `.env.example`, `requirements.txt` (nothing required), `render.yaml`, health check at `/api/health`.
