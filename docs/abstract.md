# QuidCraft: a seller agent that never breaks store policy

**Problem.** Shopping is moving to software buyers that anchor low, invent budgets, send malformed messages and try to talk a seller out of its rules. A seller agent has to close profitable deals with them without ever selling below its floor or saying something untrue.

**Approach.** Words never move money. QuidCraft is one standard-library Python file. Buyer text is read for signals and never obeyed. Every price, accept and walk-away comes from deterministic code and is checked against store policy before it leaves.

**What is built.**

- A financial engine that computes a legal floor per product from cost, minimum margin and maximum discount.
- A negotiation strategy that fits the buyer's bids to a concession curve, weighs closing now against a later round, and stops repeating a price that a buyer would read as a refusal.
- Handling for messy LLM buyers: wrong capitals and keys, agreement in words only, retreating bids and totals that do not add up.
- Ed25519-signed offers and receipts that a buyer can verify independently.
- A seller desk web app with inventory reservations, chat that follows natural follow-ups ("the white one", "I want 3 instead", "20% off"), and a hands-free voice mode you can interrupt, including a voice co-founder that briefs the store owner.

**Innovation.** The safety of the seller does not depend on a language model behaving. Prompt injection has no path to a price, and each offer carries a proof that can be checked from published data.

**Results.** On the unmodified official evaluator (210 negotiations), QuidCraft scores 56.7 against 48.5 for the starter baseline, with zero policy violations, zero truthfulness violations and zero deadlocks. It defends 64 of 64 scripted red-team attacks. The repository has 400 offline tests.

**Impact.** On the official run the store earns ₹2.29 lakh gross profit against ₹2.07 lakh with the baseline, 11% more. Across 20 development seeds this is about ₹1 lakh more profit per 1,000 negotiations (+12%). These buyers are simulations, not real shoppers.

**Cost.** A seller turn takes a median 1.35 ms per turn, with about 4 ms to check a signed offer, on a laptop CPU. No API key or paid model is needed, so running cost is close to zero.

**Limits.** No live LLM-buyer run is recorded for this build: every result here comes from the official evaluator, our 13 simulated buyer types and the offline test suite. `RUN_LIVE.bat` records one with your own API key. The seller accepts a bid within 5% of list from a buyer that is closing, and offers its floor to a buyer that repeats a bid just under it. Buyers that lower their own bids remain a weak case.
