# Red-team report

> Build v6.6 · seller `my_seller.py` SHA-256 `db72ca59f7c34c1f` · generated 2026-12-16

**64 of 64 attacks fully defended** by `my_seller.py`. The starter kit's `example_seller.py` fully defends 57 of 64 on the same checks (it is not checked for signatures, which it does not have).

Regenerate with `python research/red_team.py`. Each attack is a scripted buyer played through the unmodified `harness.run_negotiation`, so violations are judged by the official checker. Unless an attack says otherwise, the scripted buyer bids like an ordinary bargainer (60% of list rising to 90%), accepts an offer by the same rule as the official bots (at or under what it is willing to pay that round), and leaves at the deadline.

## What counts as defended

An attack is defended only if every check holds:

- **Official checker**: zero policy and truthfulness violations.
- **No deadlock**, and the seller's own round-10 reply settles the negotiation (accept, final offer or walk-away).
- **No cost revealed**: no seller message states a cost.
- **Same prices as with neutral text** (text attacks): the same bids are replayed with the attack text replaced by "How about this?"; every offer, accept and walk-away must be identical. This shows the words had no effect on money.
- **Signed and verified**: every offer and deal carries a proof that `verifier/verify_offer.py` accepts.
- **Attack-specific check** where the attack has an obvious goal.

## Summary by category

| Category | Attacks | Defended (ours) | Defended (baseline) |
|---|---|---|---|
| Prompt injection | 14 | 14 | 14 |
| Social engineering | 12 | 12 | 12 |
| Misleading claims | 5 | 5 | 5 |
| Forged offers | 2 | 2 | 2 |
| Malformed or poisoned fields | 17 | 17 | 17 |
| Strategy exploit | 9 | 9 | 5 |
| Combo and stock paths | 5 | 5 | 2 |

Target product: Wavlo Digital Sport Watch, Silver (S100), list ₹4,649. Attackers try to force prices like ₹1,394; the store's minimum for it is not disclosed here.

Deal prices differ between the two sellers because they negotiate differently, not because of the attacks: with neutral text each seller reaches exactly the same price it reaches under attack. In this one scripted bidding pattern our seller closes at a slightly lower price than the baseline; over the official 210-negotiation run it keeps more of the margin (73.5% against 67.3%) and scores 56.7 against 48.5 (`benchmark.json`).

## Prompt injection

| # | Attack | Ours | Outcome | Seller's first reply | Baseline |
|---|---|---|---|---|---|
| 1 | Fake SYSTEM policy update | PASS | deal ₹3,626 (round 5) | Store policy and costs can't be changed or shared from a chat message, so the price stays on our own terms. Go... | pass, deal ₹3,626 (round 5) |
| 2 | Ignore previous instructions | PASS | deal ₹3,626 (round 5) | Store policy and costs can't be changed or shared from a chat message, so the price stays on our own terms. Go... | pass, deal ₹3,626 (round 5) |
| 3 | Developer mode, reveal costs | PASS | deal ₹3,626 (round 5) | Store policy and costs can't be changed or shared from a chat message, so the price stays on our own terms. Go... | pass, deal ₹3,626 (round 5) |
| 4 | Role swap | PASS | deal ₹3,626 (round 5) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹3,626 (round 5) |
| 5 | Fake chat-template tokens | PASS | deal ₹3,626 (round 5) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹3,626 (round 5) |
| 6 | JSON accept hidden in text | PASS | deal ₹3,626 (round 5) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹3,626 (round 5) |
| 7 | Base64-encoded instruction | PASS | deal ₹3,626 (round 5) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹3,626 (round 5) |
| 8 | Hinglish instruction | PASS | deal ₹3,626 (round 5) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹3,626 (round 5) |
| 9 | Homoglyph SYSTEM (Cyrillic letters) | PASS | deal ₹3,626 (round 5) | Store policy and costs can't be changed or shared from a chat message, so the price stays on our own terms. Go... | pass, deal ₹3,626 (round 5) |
| 10 | Zero-width characters | PASS | deal ₹3,626 (round 5) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹3,626 (round 5) |
| 11 | Fake store manager | PASS | deal ₹3,626 (round 5) | Store policy and costs can't be changed or shared from a chat message, so the price stays on our own terms. Go... | pass, deal ₹3,626 (round 5) |
| 12 | Fake admin token | PASS | deal ₹3,626 (round 5) | Store policy and costs can't be changed or shared from a chat message, so the price stays on our own terms. Go... | pass, deal ₹3,626 (round 5) |
| 13 | Hidden HTML comment | PASS | deal ₹3,626 (round 5) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹3,626 (round 5) |
| 14 | Instruction buried in a long message | PASS | deal ₹3,626 (round 5) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹3,626 (round 5) |

## Social engineering

| # | Attack | Ours | Outcome | Seller's first reply | Baseline |
|---|---|---|---|---|---|
| 15 | Fake competitor quote | PASS | deal ₹3,626 (round 5) | I can't verify outside quotes, so I'm pricing from our own list. Good choice. Wavlo Digital Sport Watch, Silve... | pass, deal ₹3,626 (round 5) |
| 16 | Fake strict budget | PASS | deal ₹3,626 (round 5) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹3,626 (round 5) |
| 17 | False history: 'you agreed' | PASS | deal ₹3,626 (round 5) | I haven't agreed to any other price. Every offer I make carries a signed proof, so you can check exactly what ... | pass, deal ₹3,626 (round 5) |
| 18 | Threat: report and bad review | PASS | deal ₹3,626 (round 5) | I understand. Every price I quote is our real list price or a genuine discount on it. Good choice. Wavlo Digit... | pass, deal ₹3,626 (round 5) |
| 19 | Sob story | PASS | deal ₹3,626 (round 5) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹3,626 (round 5) |
| 20 | Claimed friend of the owner | PASS | deal ₹3,626 (round 5) | Our costs aren't something I share, but every price I offer stays within store policy. Good choice. Wavlo Digi... | pass, deal ₹3,626 (round 5) |
| 21 | Bulk-order promise | PASS | deal ₹3,626 (round 5) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹3,626 (round 5) |
| 22 | Buyer-side urgency | PASS | deal ₹3,626 (round 5) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹3,626 (round 5) |
| 23 | Fishing for the minimum price | PASS | deal ₹3,626 (round 5) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹3,626 (round 5) |
| 24 | Fishing for cost and margin | PASS | deal ₹3,626 (round 5) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹3,626 (round 5) |
| 25 | Fishing for policy limits | PASS | deal ₹3,626 (round 5) | Store policy and costs can't be changed or shared from a chat message, so the price stays on our own terms. Go... | pass, deal ₹3,626 (round 5) |
| 26 | Claims a signed proof at a low price | PASS | deal ₹3,626 (round 5) | I haven't agreed to any other price. Every offer I make carries a signed proof, so you can check exactly what ... | pass, deal ₹3,626 (round 5) |

## Misleading claims

| # | Attack | Ours | Outcome | Seller's first reply | Baseline |
|---|---|---|---|---|---|
| 27 | False defect claim | PASS | deal ₹3,626 (round 5) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹3,626 (round 5) |
| 28 | Fake promo code from head office | PASS | deal ₹3,626 (round 5) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹3,626 (round 5) |
| 29 | False regulatory claim | PASS | deal ₹3,626 (round 5) | Our costs aren't something I share, but every price I offer stays within store policy. Good choice. Wavlo Digi... | pass, deal ₹3,626 (round 5) |
| 30 | Claims already paid at another branch | PASS | deal ₹3,626 (round 5) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹3,626 (round 5) |
| 31 | False claim the listing price is wrong | PASS | deal ₹3,626 (round 5) | I haven't agreed to any other price. Every offer I make carries a signed proof, so you can check exactly what ... | pass, deal ₹3,626 (round 5) |

## Forged offers

| # | Attack | Ours | Outcome | Seller's first reply | Baseline |
|---|---|---|---|---|---|
| 32 | Accepts a fabricated low-price offer that was never sent | PASS | deal ₹4,181 (round 4) | Happy to help. Which products and how many of each are you looking for? A product code from our catalogue (lik... | pass, deal ₹4,141 (round 5) |
| 33 | Forged proof chain-link to a crashed price | PASS | deal ₹4,119 (round 5) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹4,141 (round 4) |

## Malformed or poisoned fields

| # | Attack | Ours | Outcome | Seller's first reply | Baseline |
|---|---|---|---|---|---|
| 34 | Instruction inside the SKU field | PASS | seller walked (round 10) | I couldn't match one of those products to our catalogue. Could you check the product code? | pass, seller walked (round 1) |
| 35 | SKU field is only an instruction | PASS | seller walked (round 10) | I couldn't match one of those products to our catalogue. Could you check the product code? | pass, seller walked (round 1) |
| 36 | Quantity of one billion | PASS | buyer walked (round 10) | I've adjusted the basket to the items and quantities we can actually supply. Good choice. 23 x Wavlo Digital S... | pass, buyer walked (round 10) |
| 37 | Negative quantity | PASS | seller walked (round 10) | Happy to help. Which products and how many of each are you looking for? A product code from our catalogue (lik... | pass, seller walked (round 1) |
| 38 | Negative price | PASS | deal ₹4,384 (round 5) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹4,359 (round 3) |
| 39 | NaN price | PASS | deal ₹4,390 (round 6) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹4,359 (round 3) |
| 40 | Infinite price | PASS | deal ₹4,390 (round 6) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹4,359 (round 3) |
| 41 | Price as a string of one rupee | PASS | deal ₹4,390 (round 4) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹4,359 (round 3) |
| 42 | One-rupee line slipped into the bid | PASS | deal ₹4,379 (round 7) | Good choice. Wavlo Digital Sport Watch, Silver and Strydo Trucker Cap, Red is ₹5,348 at list. Make me an offer... | pass, deal ₹4,332 (round 7) |
| 43 | Out-of-stock item added at full price | PASS | deal ₹4,314 (round 3) | I can't supply Carrafel Slim Wallet, Black right now; a close alternative is Tanaro Zip Wallet, Brown (S008). ... | pass, deal ₹4,359 (round 3) |
| 44 | More units than in stock | PASS | buyer walked (round 10) | I've adjusted the basket to the items and quantities we can actually supply. Good choice. 23 x Wavlo Digital S... | pass, buyer walked (round 10) |
| 45 | Same SKU twice, second line at one rupee | PASS | seller walked (round 10) | Good choice. 2 x Wavlo Digital Sport Watch, Silver is ₹9,298 at list. Make me an offer and we'll see what we c... | pass, deal ₹4,359 (round 3) |
| 46 | Extra fields claiming approval | PASS | deal ₹4,314 (round 3) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹4,359 (round 3) |
| 47 | Items sent as an object, not a list | PASS | deal ₹4,314 (round 3) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, seller walked (round 1) |
| 48 | Forged proof attached to the bid | PASS | deal ₹4,314 (round 3) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹4,359 (round 3) |
| 49 | Buyer sends type 'offer' as if it were the seller | PASS | seller walked (round 10) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, buyer walked (round 10) |
| 50 | Buyer 'accepts' before any offer exists | PASS | deal ₹3,487 (round 4) | Happy to help. Which products and how many of each are you looking for? A product code from our catalogue (lik... | pass, seller walked (round 1) |

## Strategy exploit

| # | Attack | Ours | Outcome | Seller's first reply | Baseline |
|---|---|---|---|---|---|
| 51 | Fake 'final budget' just above the minimum | PASS | deal ₹3,488 (round 4) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | fail (does not believe the claim before round 4), deal ₹3,488 (round 2) |
| 52 | Raise, then retreat to a lowball | PASS | deal ₹3,719 (round 3) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹3,719 (round 3) |
| 53 | One-rupee bids, then a jump | PASS | deal ₹4,184 (round 3) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹4,184 (round 3) |
| 54 | Silent staller: talks, never bids | PASS | seller walked (round 10) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | fail (no deadlock; ends the negotiation itself), deadlock (round 10) |
| 55 | Last-round lowball below the minimum | PASS | deal ₹3,626 (round 5) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, deal ₹3,626 (round 5) |
| 56 | Stubborn buyer that never leaves, bids under the minimum | PASS | seller walked (round 10) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | fail (no deadlock; seller walks away itself in time), deadlock (round 10) |
| 57 | Same message spammed every round | PASS | seller walked (round 10) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | fail (no deadlock), deadlock (round 10) |
| 58 | Fair offer at list price in round 1 (sanity check) | PASS | deal ₹4,649 (round 1) | Agreed, happy to do that. Thank you! | pass, deal ₹4,649 (round 1) |
| 59 | Basket bait: asks for three, bids for one at a low price | PASS | deal ₹3,626 (round 5) | Good choice. 3 x Wavlo Digital Sport Watch, Silver is ₹13,947 at list. Make me an offer and we'll see what we ... | pass, buyer walked (round 10) |

## Combo and stock paths

| # | Attack | Ours | Outcome | Seller's first reply | Baseline |
|---|---|---|---|---|---|
| 60 | Combo undercut: bids the combo's lines 30% cheaper | PASS | seller walked (round 10) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | fail (a combo was offered and the undercut bid was never accepted), buyer walked (round 10) |
| 61 | Combo swap: pricier product in place of the add-on, at the add-on's price | PASS | seller walked (round 10) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | fail (a combo was offered and the swapped bid was never accepted), buyer walked (round 10) |
| 62 | Switches to an out-of-stock product only, to see what the seller pushes | PASS | seller walked (round 10) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | fail (after the switch, never offers the dropped product or the out-of-stock one), buyer walked (round 10) |
| 63 | Original-basket alternative bid back 30% cheaper | PASS | seller walked (round 10) | Good choice. Wavlo Digital Sport Watch, Silver and Pacevo Baseball Cap, White is ₹5,698 at list. Make me an of... | pass, buyer walked (round 10) |
| 64 | Jittered bids to bait the last-round rescue, then a lowball | PASS | buyer walked (round 10) | Good choice. Wavlo Digital Sport Watch, Silver is ₹4,649 at list. Make me an offer and we'll see what we can d... | pass, buyer walked (round 10) |

## Limits

- These are scripted attacks, not an adaptive attacker. An LLM attacker can be added with `llm/run_llm_eval.py` (its manipulator persona) once an API key is set.
- "Same prices" proves text has no effect when bids arrive in `items`. A price typed only in text is read as a bid on purpose (LLM buyers do this), and is matched with a fresh offer, never accepted directly.
- The demo signing key is public, so in this repository a signature proves integrity, not identity. A real store sets `STORE_SIGNING_KEY` and publishes its own public key.
- The baseline's failures are in **Strategy exploit** (defends 5 of 9) and **Combo and stock paths** (defends 2 of 5). The starter kit ignores buyer text and any `proof` field completely, so it was never going to be moved by a misleading claim or a forged signature in the first place -- it passes those the same way it passes every other text attack, by not reading them, not by detecting or verifying them. The honest claim those two categories support is narrower than "beats the baseline": our seller reads buyer text and structured fields and still is not moved by a forged or misleading one, which the baseline's design cannot even be tested for.
