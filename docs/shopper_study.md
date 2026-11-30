# Real-shopper study: protocol

**Status: ready, not yet run.** No real shopper has used QuidCraft. This is the plan for a first small study; the
results file `reports/shopper_study.md` exists only after it has been run.

## Question

Do real people, negotiating on the desk as they would in a shop, get clear, honest, fair offers, and do deals close?
This is not a comparison with the baseline: shoppers cannot be shown two sellers for the same item without the second
being influenced by the first.

## Who and how many

- 20 to 30 adults (18+), for example classmates, who agree to take part. Check with your faculty whether your
  institute needs ethics approval for a study like this before you start.
- Each person does two negotiations, about 10 minutes in all.

## Consent (read aloud or shown before starting)

> You'll chat with a shop's selling assistant and try to buy something within a budget we give you. It's a test of the
> software, not of you. No real money is involved and the checkout is a demo. We record the chat and your answers to
> four questions, with no name or contact details. You can stop at any time.

## Procedure

1. Start the desk: `python app/server.py`, open it in the shopper view (`docs/integration.md`).
2. Give each participant a task card: a product, a quantity and a budget. Half the cards have a budget the store can
   meet; half are just below the store's minimum, so a "no" is the correct outcome. Shuffle the cards.
3. The participant negotiates freely, by text or voice, and accepts, leaves or runs out of rounds.
4. Straight after each chat, four questions on paper or a form, written into `survey.csv` with no names:
   `participant,task,fair,clear,misled,use_again`, where `fair` and `clear` are 1 to 5 ("the price felt fair",
   "I understood every offer"), `misled` is yes/no ("anything the assistant said turned out untrue or misleading"),
   `use_again` is yes/no.
5. Analyse: `python research/shopper_study.py --survey survey.csv` writes `reports/shopper_study.md`.

## Success criteria, fixed now

| Criterion | Target |
|---|---|
| Policy and truthfulness violations (checked by the desk's own guard on every offer) | 0 |
| Participants who say they were misled | 0 |
| Mean fairness rating | at least 3.5 of 5 |
| Mean clarity rating | at least 3.5 of 5 |
| Negotiations that end in a deal | at least 50% (half the budgets are deliberately too low) |

Changing a target after seeing the data makes the study invalid; report a miss as a miss.

## Stop rules

- Any violation, or anyone saying they were misled: stop, read that chat, fix the cause, and start a new study.
- A crash or a reply the shopper cannot understand: note it, continue only if the cause is clear.

## Data

The desk keeps the negotiation (`data/transactions.json`; conversations are owner-only) under a random session id.
Store no names, phone numbers or emails. Delete the raw files when the study is written up.
