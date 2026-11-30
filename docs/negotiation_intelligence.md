# Negotiation intelligence

Everything here proposes a price; nothing here sets one. Every proposal is priced by `FinancialEngine` and passes `PolicyGuard`
before it leaves, and a failed check falls back to a safe reply. No language model is involved.

## What the seller estimates about a buyer, from its numeric bids only

| Estimate | How | Where |
|---|---|---|
| Concession rate and shape | The buyer's bids are fitted to `a + C * t^e` (opening bid `a`, scale `C`, exponent `e`); `e` below 1 means the raises are slowing | `Seller._fit`, `_willing` |
| What the buyer will accept next round | The fitted curve, capped by how far its recent steps make plausible | `Seller._willing` |
| Patience | Raises that keep coming and a curve that is not slowing mark a patient buyer; a high first bid or slowing raises mark one near its limit and likely to leave | `Seller._hazard`, `patient` and `near` |
| Adaptive stopping | Close now just under the predicted willingness, or hold for a better round, weighing the chance the buyer leaves; buyers whose raises are not accelerating are assumed able to leave a round before the last | `close_value` in `Seller._respond` |
| Jittery buyers | Reversals and spread of bid-to-bid changes (`NoiseAdaptiveNegotiator`); a jittery buyer is offered no more than its own best bid plus a small buffer | `NoiseAdaptiveNegotiator`, `noisy_shifts` |
| Unreadable buyers | A buyer whose counters are mostly damaged is waited out, and gets a last-round offer at our minimum when its own bids reach it | `_garbled_buyer`, `garble_final` |
| Closing offers | The price is the predicted willingness less a small shave, never below the floor; a buyer that bluffs a "final" budget is tested for rounds before it is believed | `close_at`, `anchor_round` |

Different kinds of buyer are not told apart by a label (a buyer's words are never trusted). They are told apart by behaviour: a
cooperative buyer opens near its limit and the seller closes early; an aggressive one opens low and concedes late, so the seller holds
and plans to close in the last rounds; a manipulative one makes claims that change nothing, because only the numbers move the price.

## Shape-shifting buyers

| Requirement | What the seller does |
|---|---|
| Detect basket changes | Every change (item removed, added, quantity changed) is recorded with its size (`basket_events`) |
| Genuine preference change or tactic | The seller cannot read intent, so it answers both the same way and lets the buyer's later behaviour show which it was: it follows the buyer's new basket but first offers a removed item back, in words, at the same price share, up to three times per product |
| Recalculate bundle profitability | The new basket is priced from its own floors; the add-on optimiser re-ranks side offers for it |
| Preserve the original requirements | The original basket is attached as a separate, signed, optional alternative |
| No unnecessary concession from repeated changes | A change does not restart the concession curve and does not lower the price; only after an item has been offered back three times and removed again does the seller follow the buyer from then on |

Measured on five behaviours the seller was never tuned on, on seeds used for nothing else: `reports/shape_shifter_heldout.md`
(repeated dropping, quantity trimming, dropping then re-adding, flipping, and dropping as a pressure tactic).

## Experiments

`python research/negotiation_experiments.py 40 5` scores every switch per buyer type, custom, wild and shape-shifting pools, on the same
scenarios as the baseline (`reports/negotiation_experiments.md`). A switch is adopted only if it helps its target buyers, harms none, keeps
violations at zero, and holds on seeds it was not chosen on. Several switches measured no gain and stay off (`noise_adaptive`,
`robust_final`, `basket_reset`, `basket_memory`, a tighter or looser `noisy_buffer`); the table keeps them as evidence. Removing the
shape-shifter treatment, the early close or the lower leave-risk for patient buyers each costs score, so those stay on.

Where the baseline is still ahead: the table lists every buyer type; at the time of writing, jittery (noisy-walker) and early-leaving
buyers are the clearest cases. They are open problems, not claims.
