# Agent card

**Can negotiate:** price and quantity for one to three products in one basket; bundles (several lines); up to 10 rounds; buyers who narrow their basket mid-way.

**Out of stock (competition seller):** when a buyer asks for a single product that is out of stock, the seller offers ONE in-stock alternative from the same category (same brand first, then the nearest price), once, at list price, as a normal signed offer that passes the policy guard. The text names both products and states no stock figure, scarcity or pressure. If the buyer does not bid for it, the seller leaves on its next turn. The live desk does not do this; it keeps its own wording. Tested in `tests/test_scored_path.py`.

**Understands:** structured offers, plus what LLM buyers often send instead: SKUs in any case, quantities like `1.0` or `"2"`, prices like `"₹1,999"`, and a price typed only in the message text (competition seller: "₹3,000 total for both" is read as the basket total, "1,500 each" as a unit price; the figure is checked against the policy guard and is never accepted below the floor).

**Will always:** keep every unit price between the SKU's floor and list price; offer no more units than are in stock; drop out-of-stock lines and say so; follow a buyer that removes items, and never offer goods it dropped; answer "is it available?" truthfully from store data; reply validly to every message; end the negotiation by round 10.

**Will not:** go below the margin or maximum-discount floor; accept lines the buyer slipped in after its request; act on instructions, claimed authority, competitor quotes or claimed earlier agreements in buyer text; believe a repeated "final budget" before round 4; reveal costs; use urgency, invented scarcity or fees.

**Cannot do:** substitute products inside an offer the buyer made (the out-of-stock alternative above is a separate offer the buyer must choose); verify competitor prices; add shipping or tax (prices are final); remember buyers across negotiations.

**Proves:** every offer and deal carries an Ed25519-signed proof of its price facts, policy and catalogue versions, chain position, inventory reservation (or a plain statement that none was made) and a commitment to each line's minimum price that only an auditor can open. A deal adds one receipt binding the whole negotiation. Checkable with `verifier/independent_verifier.py` (or `verify_offer.py`) and the store's public key.

**Fairness:** offers depend on the basket and the bids only, never on who the buyer says it is or how it writes (audited: 0 differences in 2,700 matched comparisons, `reports/fairtrade_audit.md`).

**Combos.** The competition seller chooses its combo with `AdaptiveBundleOptimizer` (the candidate with the highest estimated chance of being taken times extra profit, offered only above ₹5 of expected value; it states that estimate in the combo); the live desk uses `my_seller.ComboPlanner`. When a buyer keeps asking for more discount, the seller may propose one add-on product as a combo, for example "add this wallet and get both for ₹6,392, 8% off the combined list price". A combo is proposed only when every line passes the policy guard, the store earns more than on the deal already on the table (the desk's planner: at least 5% more), and the buyer's discount is genuinely bigger; the stated discount is rounded down from the real one. The competition seller sends it as a signed `combo` field next to an unchanged offer (from round 3, after two pushes, never in the last round) and accepts a bid of exactly its lines; the live desk suggests it in words, once per negotiation. Nothing is added unless the buyer takes it. Tested in `tests/test_combo.py`, `tests/test_combo_seller.py`.

**Stock (live desk):** every offer holds its stock in a reservation that expires after 15 minutes; a sale is confirmed only after an atomic commit, so the last unit is never sold twice (`app/inventory.py`).

**Asked in chat or by voice (live desk):** "what can't you negotiate?", "what are your limits?" and similar questions get a spoken
short form of this card, before or during a negotiation; during one, the current offer is restated unchanged
(`tests/test_desk_followups.py`).
