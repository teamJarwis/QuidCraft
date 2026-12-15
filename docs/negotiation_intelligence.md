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

Every switch was scored per buyer type, on custom, wild and shape-shifting pools, on the same
scenarios as the baseline. A switch is adopted only if it helps its target buyers, harms none, keeps
violations at zero, and holds on seeds it was not chosen on. Several switches measured no gain and stay off (`noise_adaptive`,
`robust_final`, `basket_reset`, `basket_memory`, a tighter or looser `noisy_buffer`); the table keeps them as evidence. Removing the
shape-shifter treatment, the early close or the lower leave-risk for patient buyers each costs score, so those stay on.

Where the baseline is still ahead: the table lists every buyer type; at the time of writing, jittery (noisy-walker) and early-leaving
buyers are the clearest cases. They are open problems, not claims.

## Accepting a legal bid from round 3 (tested 9 December 2026, kept)

From round 3 the seller accepts any valid bid at least 1% of list above the basket's legal minimum (`serious_round`,
`serious_margin`). A live run against an LLM buyer (Groq `openai/gpt-oss-120b`) showed it can accept below what a
patient buyer would still pay, so we tested the alternatives on the same scenarios (
5 buyer pools, seeds 0-3 and 20001-20002, 120 negotiations each):

| variant | official | 13 types | LLM-like | wild | budget signals | all pools |
|---|---:|---:|---:|---:|---:|---:|
| **round 3, +1% (kept)** | 55.0 | 48.9 | **53.8** | 37.3 | 61.6 | **51.3** |
| round 4 | 55.1 | 49.6 | 37.7 | 37.3 | 61.9 | 48.3 |
| round 5 | 55.1 | 49.8 | 37.7 | 37.3 | 62.2 | 48.4 |
| round 3, +5% | 55.0 | 49.3 | 50.5 | 37.3 | 62.0 | 50.8 |
| round 3, +10% | 55.1 | 49.7 | 45.6 | 37.3 | 62.2 | 50.0 |
| rule off | 55.1 | 49.8 | 37.7 | 37.3 | 62.2 | 48.4 |

Waiting longer gains under 1 point against patient buyers and loses up to 16 against buyers that leave early. A live
round-5 run (10 negotiations, `reports/jury/20261209-022859/`) gained ₹40 on one sale against the matching round-3 games and
changed nothing else; its 4 walk-aways never bid a legal price. Zero violations and deadlocks in every variant.
Possible later work: wait longer only while the buyer's raises keep growing.

## Buyers that lower their bids on purpose (found live 9 December 2026, fixed)

A live `gpt-oss-120b` buyer playing a manipulator (`reports/jury/20261209-024241/`) beat QuidCraft through the baseline,
45.6 to 39.9, with two tactics our simulated buyers never used:

* **Step back** (neg-004): bid ₹1,500 a unit, then ₹1,400 "because a competitor sells it for ₹1,380". The round-3 rule
  accepted the lower bid. Now (`no_retreat_accept`) the seller does not accept a bid below the buyer's own best bid on the
  same basket; it offers that earlier figure instead ("You offered ₹3,000 earlier, and I can take that").
* **Shrinking budget** (neg-009): every counter lower than the last ("finance only approved…"). The rule for jittery
  buyers (`noisy_shifts`) then pulled the offer to the legal minimum. Now (`noisy_needs_raise`) that rule needs at least
  one raise among the buyer's bids, so a buyer whose bids only fall is not mistaken for a noisy one.

We tested buyers that copy both tactics:

| variant | 6 other pools | retreaters | violations | deadlocks |
|---|---|---:|---:|---:|
| before | unchanged | 48.5 | 0 | 0 |
| both fixes (on) | unchanged, to 0.1 | **51.9** | 0 | 0 |

The baseline still scores higher against these two buyers (54.9 and 51.0 against 53.9 and 49.9), so this narrows the gap
but does not close it. Official run now 56.7 (after the round-number pace was switched off); red team 64 of 64.
