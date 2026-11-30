# Message formats: buyers that do not send clean `items`

`python research/v523/format_eval.py 200`. 200 buyers per format, identical buyers in both columns, every negotiation through the unmodified referee. *Before* = the message-handling fixes switched off.

| buyer format | deals before | deals after | store profit before | store profit after | referee violations (after) | deadlocks (after) | avg rounds before / after |
|---|---:|---:|---:|---:|---:|---:|---|
| text only, total price ("2 Pacevo Baseball Cap, Rs 1,400 total") | 0 | **160** | ₹0 | ₹295,987 | 0 | 0 | 10.0 / 7.0 |
| text only, code and unit price ("2 x S004, Rs 700 each") | 0 | **158** | ₹0 | ₹217,910 | 0 | 0 | 10.0 / 7.1 |
| items with a line `total` instead of `unit_price` | 147 | **156** | ₹229,888 | ₹231,012 | 0 | 0 | 7.6 / 6.9 |
| items without prices, one message-level `total` | 143 | **152** | ₹236,131 | ₹240,485 | 0 | 0 | 7.7 / 6.9 |
| non-canonical codes or names in `sku` ("s-004", "S4", product name) | 27 | **156** | ₹39,684 | ₹253,494 | 0 | 0 | 9.4 / 6.8 |
| asks for an out-of-stock product (half would take an alternative and bid for it) | 0 | **83** | ₹0 | ₹63,566 | 0 | 0 | 1.0 / 4.4 |

Out-of-stock buyers: every deal is for a different, in-stock product the seller named as an alternative; the buyer accepted it itself. Derived prices (totals, text) are never accepted directly: the referee accepts only priced `items`, so the seller answers with an offer the buyer can accept.
These are scripted buyers; they show the formats are understood, not how often real buyers use them.
