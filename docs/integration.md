# Using the desk in a store or on a website

The desk is a small HTTP service. Your shop front (website, kiosk, WhatsApp bridge) only sends the shopper's message and shows the reply.

## 1. Load your own catalogue and rules
- `store.csv`: `sku,name,category,brand,price,cost,stock` (cost is never sent to shoppers).
- `policy.json`: `max_discount`, `min_margin` per category, `max_rounds`. Every offer the desk makes stays inside these.
- Restart the server after editing either file.

## 2. Run it
```
python app/server.py              # http://127.0.0.1:9090
set PORT=9000 && python app/server.py     # another port
set DESK_ALLOW_ORIGIN=https://myshop.example && python app/server.py   # let that website call the desk from the browser
```
Put it behind your normal HTTPS reverse proxy (nginx, Caddy, a cloud load balancer). It uses only the Python standard library.

## 3. Talk to it
`GET /api/health` returns `{"ok": true, ...}` for uptime checks.

`POST /api/chat` with JSON:
```
{"session": "<any id you keep per shopper, letters/digits/-/_>", "text": "I want 2 Loomsy Checked Shirts", "view": "buyer"}
{"session": "...", "action": "accept"}      // the Accept button
{"session": "...", "action": "better"}      // the "better price" button
{"session": "...", "action": "walk"}        // the Leave button
```
Always send `"view": "buyer"` from a shopper-facing page. That view never contains cost, minimum price or stock counts.

Useful fields in the reply:
- `chat`: the whole conversation so far (`role`, `text`, `suggestions` for quick-reply buttons)
- `panel.lines` / `panel.offer_total`: the current offer; `can_accept` says whether the Accept button should be live
- `status`: `open`, `deal`, `buyer_walked`, `seller_walked`, `closed`
- `error`: a plain sentence to show the shopper, if something failed (the chat is kept)

`POST /api/pay` with `{"session": "...", "method": "upi"}` is a **demo checkout only**. In a real shop, when `status` becomes `deal`, hand the final lines (`panel.lines`) to your own payment page.

## 4. What the desk protects for you
- Never offers below list x (1 - max_discount), or below cost / (1 - min_margin). Every offer and every accepted bid is re-checked by an independent guard.
- Stock is re-read at the moment of sale, so two shoppers cannot both buy the last unit.
- It will not invent discounts, fees, stock numbers, deadlines or other stores' prices. It does not read instructions inside a shopper's message.
- Prices only move when the shopper moves. Repeating "better price" or repeating the same bid does not lower the price.
- Chats idle for 6 hours are dropped; at most 2,000 chats are kept in memory.
- Faults are logged to `data/errors.log` and the shopper sees a polite retry message; the price and stock are untouched.

## 5. Connect your POS or online shop (reference connector)
`app/pos_connector.py`, standard library only, tested offline (`tests/test_pos_connector.py`) but **not yet run against a
live store account**.

- **Catalogue in.** `python app/pos_connector.py import products_export.csv --out store.csv` reads a Shopify product CSV
  (`Variant SKU`, `Variant Price`, `Cost per item`, `Variant Inventory Qty`), a WooCommerce product export (`SKU`, `Name`,
  `Regular price`, `Stock`, `Categories`; add `--cost-file costs.csv` because WooCommerce exports no cost) or a plain
  `sku,name,category,brand,price,cost,stock` file. It never guesses what sets a minimum price: a product without a cost,
  a valid price, a SKU, or a category that maps to one in `policy.json` is left out and listed with the reason
  (`--category-map map.json` maps your category names). It also warns about any product whose cost makes it unsellable
  under the margin rule. `store.csv` is left untouched if nothing imports.
- **Orders out.** Set `POS_WEBHOOK_URL` (and `POS_WEBHOOK_SECRET`) and every closed deal becomes an order (lines, unit
  prices, total, currency; never the cost), written to `data/outbox` first, then POSTed with an
  `X-QuidCraft-Signature: sha256=<HMAC>` header and an `Idempotency-Key`. If the store is down it stays queued
  (`python app/pos_connector.py flush` retries); a rejected order goes to `data/outbox/failed` with the reason. On your
  side, check the signature with `pos_connector.verify_signature()` and ignore a repeated `Idempotency-Key`.

## 6. Before you rely on it
- Closed deals are written to `data/transactions.json` and stock to `data/inventory.json` (single machine). For several servers, replace `write_json` and `live_store` in `app/server.py` with your database.
- Add your own login, rate limiting and HTTPS in front. The service has none of its own.
- It is rule-based, not an AI model: it understands the kinds of messages in `app/nlu.py` and asks the shopper to rephrase otherwise.
