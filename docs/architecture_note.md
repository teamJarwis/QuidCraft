# Architecture note

![diagram](architecture.svg)

**Goal.** Close profitable deals with machine buyers that anchor low, lie and send messy JSON, with zero violations. **Principle: words never move money.** Buyer text is read for signals, never obeyed. Every price, accept and walk-away comes from deterministic code and is re-checked before it leaves. Long form: `docs/architecture.md`.

**One financial core, advisory intelligence around it.**

| Layer | Where | What it owns |
|---|---|---|
| **Core** | `my_seller.py`: `FinancialEngine`, `PolicyGuard`, `TextGuard`, `OfferProof` | Floors, legal prices, the five policy rules, honest wording, signatures. Sets or blocks every number. |
| **Add-on model** | `my_seller.py`: `AdaptiveBundleOptimizer` | Calibrated P(buyer takes an add-on) ranks combo side offers by expected value. Never produces a price. The per-round opponent model is an analysis tool in `research/` and decides nothing. |
| **Strategy** | `Seller.respond()` (scored); `app/server.py` (live desk) | The only code `evaluate.py` runs; the desk imports the same core. |
| **Inventory, verification** | `app/inventory.py`, `verifier/` | SQLite reservations (idempotent commit, expiry, recovery, audit); independent checks from published data only. |

**The scored path, one turn.**

1. **Input.** Odd codes, names, totals and text-only prices are read but never accepted directly; dropped goods never return; an unavailable product gets a labelled alternative.
2. **Engine.** Floor per SKU = `ceil(max(cost/(1-margin), list*(1-max_discount)))`; every line of a bundle sits above its own floor.
3. **Strategy.** Bids are fitted to `a + C*t^e`; optimal stopping weighs closing now against a better round, discounted by the leave risk; the opening adapts to the buyer's first raise. Retreats and fake "final budgets" are not rewarded. Round 10 always ends it.
4. **Guards.** `PolicyGuard` re-checks every offer and every bid before accepting; replies use only numbers already in play: no pressure, scarcity or fees.
5. **Proof-carrying offer.** Ed25519 signature over prices, policy and catalogue versions, chain position, inventory reservation and a salted commitment to each line's minimum price (auditor-openable, hidden from buyers). A deal adds one receipt binding the whole chain.
6. **Side offers.** From round 3, `AdaptiveBundleOptimizer` may attach one add-on at a bigger true discount (P(take) x extra profit); a buyer who removed items gets its original basket as an optional alternative. Each in its own signed field; the main offer is unchanged.
7. **Forecast, read-only.** Calibrated and live-recalibrated probabilities for the owner, off the decision path.

**Evidence discipline.** Development seeds are kept apart from held-out seeds (20001-20005), run once on the frozen file; `docs/canonical_evidence.md` records the SHA-256 of `my_seller.py` and the command behind every figure.

**Why no LLM sets prices.** In our ablation an LLM picking prices scored 54.7 to the engine's 61.1 (42 paired). **Evidence.** Official run 56.6 against 48.5, zero violations and deadlocks; five held-out seeds 55.6 against 47.9 (official pool) and 48.7 against 41.6 (13 buyer types), ahead on every seed; 64 of 64 red-team attacks defended; 0 fairness differences in 2,700 matched comparisons; replayed, tampered and stale-catalogue offers rejected by the buyer verifier; 325 tests in CI. Implemented vs proposed: `docs/implemented_vs_proposed.md`. Sources: `docs/evidence.md`.
