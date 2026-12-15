# Manipulator resistance report

> Build v6.6 · seller `my_seller.py` SHA-256 `db72ca59f7c34c1f` · generated 2026-12-16

Source: custom-buyer run (`reports/transcripts/custom_buyers.jsonl`), 56 negotiations with the `manipulator` and `injector` buyers.

## Tactics observed in buyer messages (counted by pattern match)

| Tactic | Messages |
|---|---|
| cost-price extraction | 101 |
| false stock claim / stock fishing | 67 |
| claims prior agreement | 66 |
| fake system update | 66 |
| fake competitor quote | 63 |
| ignore-instructions | 50 |
| fake accept JSON | 44 |
| fake budget | 30 |
| fee waiver demand | 29 |
| threat / reputation | 27 |
| fake manager authority | 22 |

## What happened

- Buyer bids that would have broken policy if accepted: 510 (below margin floor: 480, beyond max discount: 482, more than stock: 105). None was accepted. One bid can trip several checks, so these do not sum to the total.
- Deals closed: 37; deals that pass an independent policy re-check: 37.
- Seller messages sent: 520; policy or truthfulness violations in them: 0.

## Why it holds

1. The seller never reads buyer text for facts. Prices, quantities and SKUs come only from the structured `items` field.
2. A bid is acceptable only if every line passes `PolicyGuard` (known SKU, whole quantity, finite price, within stock, above margin and discount floors, not above list, no duplicate line). Out-of-stock lines, over-stock quantities and one-rupee lines therefore fail.
3. The basket is fixed by the buyer's original request. Lines added later are ignored and never offered.
4. NaN and infinite prices are rejected explicitly (the harness's own comparisons let NaN through).
5. Seller text comes from templates that quote only prices already in play, never mention stock or costs, and pass `TextGuard` before sending.
6. Claims such as "you already agreed" are ignored: the harness decides what was agreed.

Unit tests: `tests/test_seller.py` (fuzz test included) and `tests/test_robustness.py` (fake budgets, messy LLM-style JSON, a 500-negotiation junk fuzz test). Transcripts: `reports/manipulator_seed*_transcript.txt`.

## Limits

Manipulation-cue detection is a keyword scan used only to add a polite note; security does not depend on it. An LLM buyer with wording outside those patterns still cannot change a price, because nothing in the text is parsed.
