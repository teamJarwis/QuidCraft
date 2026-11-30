# Pilot plan: putting the seller agent in front of real buyer agents

This is a plan, not a report: no store has run it yet. One piece of it has been dry-run, though, not just
described: `research/shadow_dry_run.py` replays week 1's shadow-mode mechanics (every would-have-offered price
logged with its signed proof, independently re-verified rather than trusted, sampled into the same 50-log
review format the owner would read) against 50 recorded live-LLM-buyer negotiations — real model-driven buyer
behaviour, the closest thing to real buyer-agent traffic available without a real store (`reports/shadow_dry_run.md`:
131 offers checked, 0 proof failures). That proves the logging-and-verification loop works; it is not evidence
about conversion, margin or complaints, which still need a real store's real traffic. It sets out how a small Indian online store could try the agent safely in four weeks, what it would measure, and when it would stop.

## Who it is for

A direct-to-consumer store with 100 to 2,000 products and set margins per category. Typical examples sell watches, bags, apparel or electronics accessories. It would get buyer-agent traffic from shopping assistants that compare prices and ask for discounts. The store already has a list price, a cost and a stock count for each product, which is all the agent needs (`store.csv`, `policy.json`).

## Four weeks, in three steps

| week | mode | what happens | who can lose money |
|---|---|---|---|
| 1 | **Shadow** | Buyers see the normal fixed price. For each request, the agent also decides what it *would* have offered, and logs it with its signed proof. The owner reviews 50 of these logs. | nobody |
| 2 to 3 | **Limited live** | One category with the widest margin (accessories, 35% minimum margin), at most 10% of chats, `max_discount` capped at 0.10 (not 0.25). Every offer is signed; the owner sees every deal on the dashboard the same day. | the store, bounded by the cap |
| 4 | **Review** | Compare the live chats with matched fixed-price chats from the same weeks. Decide whether to stop, keep the same settings, or add a second category. | |

## What it measures

| measure | why it matters | where it comes from |
|---|---|---|
| Conversion: deals per chat | does bargaining win sales that a fixed price loses? | dashboard, Transactions |
| Margin kept: profit as a share of list-price profit | does it give away too much? On the dev set it keeps 73.3%, against 67.3% for the kit's baseline | `evaluate.py` style scoring on the pilot log |
| Policy and truth violations | must stay at **0**; any one stops the pilot | the same checker as the official harness |
| Time to deal (rounds) | buyer agents leave if it drags; on the live gpt-oss runs most leave by round 4 | transcripts |
| Proof failures reported by buyers | must be 0; a failure means tampering or a bug | `verifier/verify_offer.py` |
| Complaints and refunds on bargained orders | the human cost, which no simulator measures | the store's own support system |

## Guardrails

- **Hard limits in code, not in a prompt.** `PolicyGuard` rejects any offer below `cost / (1 - min_margin)` or beyond `max_discount`, whatever the buyer says. This is tested against 52 red-team attacks (`reports/red_team_report.md`).
- **A tighter policy for the pilot.** Lowering `max_discount` in `policy.json` is the only change; no code changes.
- **A kill switch.** Stopping the server sends shoppers back to the fixed price. The store's own checkout never depends on the desk.
- **Signed offers.** Every price the agent gives is signed with the store's own key (`STORE_SIGNING_KEY`, kept in the host's secrets). A buyer, a marketplace or the store can prove later what was offered, and a forged or altered offer is caught (`reports/tamper_demo.md`).
- **No personal data.** The agent sees only the chat and the basket. It stores no names or payment details.

## Cost

The engine needs no API key and no GPU: about 2.1 ms of CPU per turn (`reports/latency.md`), which is under ₹1 per 1,000 negotiations on a small server (`docs/cost_and_feasibility.md`). A buyer agent checking a signed offer spends about 4 ms. The pilot's main cost is the owner's review time: about 30 minutes a day in week 1 and 10 minutes a day after that.

## When to stop

- **Stop at once** if there is any policy or truth violation, any proof failure that is not explained by tampering, or any order a customer disputes because of the price the agent gave.
- **Stop at week 4** if margin kept on bargained deals is more than 5 points below fixed-price deals in the same category, *and* conversion did not rise.
- **Expand** to a second category if conversion rose and margin kept stayed within 5 points.

## What a pilot would still need (from `docs/limitations.md`)

- Stock reserved at the moment of the deal, through the store's order system, so two buyers cannot buy the last unit.
- A connector to the store's platform (Shopify, WooCommerce or a custom backend) in place of `store.csv`. The desk's HTTP API (`docs/integration.md`) is the interface.
- Retuning on the store's own chat data. The current settings come from simulated and LLM buyers, not real shoppers.
