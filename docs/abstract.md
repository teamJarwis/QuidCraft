# QuidCraft: a seller agent that negotiates with AI buyers and cannot be talked below its margin

**Problem.** Machine buyers anchor low, bluff about budgets, inject instructions and send malformed JSON. A store needs profit from them, and a guarantee that no message can push a price below policy.

**Architecture and safety boundary.** Buyer text is never obeyed. A deterministic core computes every floor from cost, margin and discount limits; a strategy layer proposes prices from the buyer's numeric bids only; an independent guard re-checks every offer and every accepted bid, and a failed check falls back to a safe reply. No language model sits in the price path (an LLM choosing prices scored 54.7 against the engine's 61.1 over 42 paired runs), so AI only words optional text.

**What makes it different: proof-carrying offers.** Each offer is Ed25519-signed over its prices, catalogue and policy versions, its place in a hash chain and a sealed commitment to its minimum price. A buyer's agent verifies it with public data only, through a one-call verifier returning structured reasons. All 1,880 altered offers were caught with no false alarms; replayed and stale-catalogue offers are rejected. A deal ends with a signed receipt. The published demo key proves integrity, not seller identity.

**Results.** Official evaluator, unmodified: **56.6 vs 48.5** for the starter kit, 0 violations, 0 deadlocks against 21. The store earned **₹2.29 lakh** against **₹2.07 lakh**: **10% more**. Over 20 development seeds: 54.2 vs 46.0, ahead on all 20, **about ₹1 lakh more profit per 1,000 negotiations (+12%)**. On five held-out seeds, run once after the code was frozen, the official pool scored 55.6 vs 47.9 and a 13-buyer-type pool 48.7 vs 41.6, ahead on every seed with 0 violations; two buyer types tie the baseline. Safety: 64 of 64 scripted attacks defended (starter kit 57), no unsafe offer in 3,000 random malformed negotiations, identical prices for identical buyers in 2,700 pairs, and 100 buyers competing for 10 units bought exactly 10.

**Cost.** 2.1 ms per turn, signing included; 5 ms to check an offer; 16.0 seconds of computing per 1,000 negotiations: **about ₹0.018 per 1,000 negotiations** at an assumed ₹4 per core-hour. No GPU, no API key.

**Limitations.** Buyers are mostly simulated. Live AI buyer runs are small pilots. One model family so far, and none counts as evidence for this exact code. We wrote every attack; no live AI attacker has run. Stock is safe on one machine only, and there is no real store yet. Implemented and proposed features are separated in `docs/implemented_vs_proposed.md`.

**Build.** `my_seller.py`, one standard-library file, official interface; 325 automated tests. Every number traces to `docs/canonical_evidence.md`, which records the code hash.
