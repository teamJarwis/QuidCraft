# Code map: `my_seller.py`

`my_seller.py` is one file on purpose: the official harness loads a single seller file, and the brief asks for it to run
standalone with the standard library only. Inside, it is split into single-purpose classes, and the live desk
(`app/server.py`) imports the same classes, so the scored seller and the demo share one financial core. Line numbers are
for build v6.6 (seller unchanged since v6.4) (`python research/build_info.py` prints the seller hash).

## How one turn flows

`Seller.respond()` → records the bid as the referee sees it (accept gate) → `_canonical()` / `_normalise()` read the message
→ `_respond()` updates the buyer model and decides → `PolicyGuard` checks the price → `Voice` + `TextGuard` word it →
`OfferProof` signs it. Any exception returns a safe fallback reply instead of crashing.

## Money and safety

| Lines | Name | What it does |
| ---: | --- | --- |
| 134-186 | `FinancialEngine` | Legal floor per product: max(cost / (1 − min margin), list × (1 − 25%)), rounded up; profit of any price |
| 198-222 | `_to_int`, `_to_price` | Read quantities and prices written any way ("₹1,999", "2 "); anything ambiguous is refused |
| 225-261 | `PolicyGuard` | The harness's own policy rules plus NaN/inf and duplicate-line checks; every outgoing price passes it |
| 278-292 | `TextGuard` | Keeps replies honest: no cost figures, no stock or scarcity claims, no fees, no unsupported numbers |
| 1210-1220 | `neutral_stock_wording` | Removes stock-claim phrases from text |

## Words

| Lines | Name | What it does |
| ---: | --- | --- |
| 325-464 | `Voice` | Phrase templates for every kind of reply |

## Proofs (signed offers)

| Lines | Name | What it does |
| ---: | --- | --- |
| 473-559 | `_ed_*`, `ed25519_public_key`, `ed25519_sign` | Ed25519 (RFC 8032) in pure Python; the `cryptography` package is used instead when installed, with byte-identical signatures |
| 562-577 | `canonical`, `_sha`, `catalogue_view` | The exact bytes signed; the published catalogue without costs |
| 583-711 | `OfferProof` | Signs every offer and deal: price facts, policy and catalogue hashes, chain position, an HMAC commitment to each line's minimum |
| 1223-1235 | `lines_digest`, `compact_proof` | Short hashes shared with `verifier/verify_offer.py` |

## Baskets and stock

| Lines | Name | What it does |
| ---: | --- | --- |
| 714-788 | `ComboPlanner` | When a buyer keeps pushing, a structured side offer instead of a deeper cut |
| 794-908 | `AdaptiveBundleOptimizer` | Which add-on to offer, by expected extra profit (only above ₹5 expected) |
| 919-1019 | `CatalogueMatcher` | Matches SKUs and product names written any way; strict, never guesses |
| 1022-1095 | `BasketReconciliationEngine` | Follows a buyer who adds or removes items mid-negotiation |
| 1098-1167 | `StockLedger` | Atomic stock holds when many buyers share one store |

## Reading the buyer

| Lines | Name | What it does |
| ---: | --- | --- |
| 1170-1189 | `_sigmoid`, `_median`, `_robust_bid` | Helpers; the buyer's best bids, robust to one outlier |
| 1238-1279 | `NoiseAdaptiveNegotiator` | Buyers whose bids jump up and down |
| 1282-1312 | `AdaptiveOpeningStrategy` | How high to open, from the buyer's first bid and wording |

## The negotiation loop: `Seller` (1336-2718)

| Lines | Method | What it does |
| ---: | --- | --- |
| 1358-1408 | `start` | New negotiation: fresh state, fresh proof chain |
| 1410-1456 | `respond` | Entry point the harness calls; accept gate; safe fallback on any error |
| 1458-1501 | `_canonical` | Bends malformed messages back into the protocol (JSON strings, wrong case, odd keys) |
| 1503-1543 | `_agreement_reply` | "Deal!" with no accept and no price: confirms the standing offer |
| 1548-1597 | `_cant_accept_reply` | A bid that pays enough but cannot be accepted as sent: repeats the offer exactly |
| 1619-1653 | `_maybe_alternative` | Smaller basket after the buyer drops items |
| 1706-1741 | `_maybe_combo` | Attaches the combo side offer |
| 1848-1884 | `_normalise` | Buyer lines in canonical form (SKU case, quantities, prices) |
| 2096-2124 | `predict_buyer` | Forecast of the buyer's limit and walk risk, for display only (the web app's decision panel) |
| 2126-2587 | `_respond` | The decision: willingness curve, chance the buyer leaves, close or wait, concession step, near-list and near-floor closing |
| 2594-2648 | `_downsize_plan` | A smaller basket inside the buyer's budget when the full order cannot reach the floor |

Settings live in `CONFIG` at the top of the file (lines 29-125); each one is a named, commented switch.
