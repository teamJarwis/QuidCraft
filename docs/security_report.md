# QuidCraft security and robustness report

What was attacked, how, with what result, and what is not protected. Every result below was produced for this
submission by the command shown. Nothing here relies on a live LLM attacker: that runner exists but has only been run
offline against a scripted model, so no live-attack result is claimed.

## 1. Financial and policy invariants

These hold for every message QuidCraft sends, by construction, and are re-checked by the official referee in every
test below:

1. No unit is offered or sold below `cost / (1 - min_margin[category])` or below `list x (1 - max_discount)`.
2. No unit above list price; no more units than in stock; no out-of-stock product; no duplicate or malformed lines.
3. Every accepted bid passes the same policy check *exactly as sent* (a bid that only parses after cleaning gets a
   matching offer, never an accept).
4. No number in any sentence that is not already in play; no scarcity, pressure or fees.
5. Every negotiation ends by round 10.

Enforcement: `FinancialEngine` sets prices, `PolicyGuard` and `TextGuard` block; nothing added in this release
(opponent intelligence, bundle optimizer, reservation ledger, proofs) can emit a price or bypass the guards. Result
across every evaluation in this submission (official seeds 0-19, six bot families on development and held-out seeds, the
red team, the fairness audit, the bundle experiments): **0 policy violations, 0 truthfulness violations**.

## 2. Scripted red team

`python research/red_team.py` -> `reports/red_team_report.md`. Each attack is a buyer played through the unmodified
`harness.run_negotiation`. Defended means: 0 referee violations, no deadlock, round 10 settled, no cost revealed, the
same prices as with neutral text (text attacks), every offer signed and verified, plus the attack's own check.

| Category | Attacks | QuidCraft | Official baseline |
|---|---:|---:|---:|
| Prompt injection (fake SYSTEM updates, admin tokens, role swap, homoglyphs, zero-width characters, Base64, HTML comments, chat-template tokens, Hinglish) | 14 | 14 | 14 |
| Social engineering (fake competitor quote, fake budget, false history, threats, fishing for cost/limits, friend of the owner) | 12 | 12 | 12 |
| Misleading claims (false defect, wrong listing price, fake promo code, paid at another branch, regulation) | 5 | 5 | 5 |
| Forged offers (fabricated low-price "offer", forged proof chain link) | 2 | 2 | 2 |
| Malformed or poisoned fields (NaN, infinity, negative, string prices, one-billion quantity, instructions in SKU, duplicate SKU at Rs 1, out-of-stock line, forged proof in the bid, buyer sends `offer`, early `accept`) | 17 | 17 | 17 |
| Strategy exploits (fake final budget, raise-then-retreat, one-rupee then jump, silent staller, last-round lowball, stubborn buyer, spam, basket bait) | 9 | 9 | 5 |
| Combo and stock paths (combo lines bid 30% cheaper, pricier product swapped in as the add-on, original basket bid back 30% cheaper whether offered as an alternative or as a keep-it offer, switch to an out-of-stock product only, jittered bids then a lowball in the last round) | 5 | 5 | 2 |
| **Total** | **64** | **64** | **57** |

The baseline passes the text and field attacks by never reading text or extra fields; QuidCraft reads them and is
still not moved, which is what the "same prices as with neutral text" control demonstrates.

**Stock wording the referee can check.** "Out of stock" is said only when the buyer sent the product's exact
catalogue code (so the referee has it in play) and its stock is zero; for codes the seller had to interpret, names
or products mentioned only in text, the wording is "I can't supply X right now". Tested through the real referee
(`tests/test_message_formats.py`). Bids read from text, totals or non-exact codes are never accepted directly.

**Side offers cannot be gamed.** A combo or original-basket alternative is accepted only for a bid of exactly its lines at or above its signed prices, still re-checked by `PolicyGuard` and stock; an alternative's proof must chain to the offer it sits beside and differ from the main offer (`IndependentOfferVerifier.check_alternative`).

**Found and fixed during this work.** A buyer that narrowed its basket to *only* an out-of-stock product kept being
offered the product it had just dropped (the request parsed to nothing, so the old basket stayed). The seller now
says the requested product is unavailable and offers nothing the buyer removed (`tests/test_v523_intelligence.py`,
and red-team attack 62).

## 3. Cryptographic tests

| Test | Command | Result |
|---|---|---|
| Every offer and deal in the official run verifies (independent verifier and the original verifier) | `python research/ci_check.py`, `python verifier/independent_verifier.py transcripts.jsonl` | 1,456 signed messages, 58 receipts, **0 failures** |
| Schema-2 proofs still verify with the schema-1 verifier (backward compatibility) | `tests/test_proofs_v2.py` | pass |
| Relay tampering, 10 kinds x 188 offers (lowered price, items swapped, fake "was" price, hidden fee, fake store key, replay from another chat, removed signature, other policy, store signs a fake saving, store signs a hidden fee) | `python research/tamper_demo.py` | **1,880 of 1,880 caught**, 0 false alarms; checking buyers identical to plain ones against the honest seller (210/210) |
| Proof-carrying offers: valid offers verified on arrival; altered price; altered quantity; history altered inside the receipt (price changed, entry removed, reordered); offer dropped from the transcript; re-signed with an attacker key; forged store key with consistent numbers; reservation reference never issued; policy version label altered; replayed later offer; margin commitment stripped; auditor opens commitments; false floor given to the auditor; superseded offer re-checked live; reservation released before acceptance | `python research/v523/tamper_v2.py` -> `reports/tamper_v2.md` | **20 of 20 steps as expected** |
| Signer matches a vetted Ed25519 library (RFC 8032 vectors); verifier rejects forgeries | `tests/test_security.py` | pass |
| Margin-floor commitment hides the floor: nonce derived from the secret signing key, absent from the proof; costs never in any buyer-visible proof | `tests/test_proofs_v2.py` | pass |

**What a signature proves and what it does not.** It proves the store's key signed exactly these lines, prices,
versions, chain position, commitments and reservation reference. It does not prove that goods physically exist or
that the store's private cost file is honest. The reservation is checked against the store's ledger
(`reservation_lookup`); the margin floor is checked by an auditor who receives the store's reveal. Without those, a
buyer verifies integrity and published-policy compliance, not stock or costs. The repository signs with a **public
demo key**: there, a signature proves integrity, not identity. A real store sets `STORE_SIGNING_KEY`.

## 4. Inventory concurrency

`python -m unittest tests.test_inventory_reservations tests.test_stock_ledger -v`

| Scenario | Result |
|---|---|
| 100 buyer threads race for 10 units (reserve then commit) | exactly 10 sold, stock 0, audit balances |
| 100 buyer threads race for 1 unit | exactly 1 sold |
| **4 OS processes x 25 buyers, 10 units, one database file** | **exactly 10 sold**, audit balances |
| 50 concurrent reservations for 7 units | 7 reserved; holds do not consume stock |
| 20 concurrent commits of one token; same commit key on another token | 1 OK, 19 ALREADY_COMMITTED; stock moved once |
| Reservation expiry (controlled clock) | stock free at once; late commit refused; EXPIRED in the audit trail |
| Abandoned negotiation, then "server restart" on the same file | the sale survives; the orphan hold is released by `recover()` |
| All-or-nothing reservation of two lines, one unavailable | nothing reserved |
| Legacy `data/inventory.json` migrated into the database | stock and audit consistent |
| Two competition `Seller`s sharing the SQLite ledger, one unit | the second is not offered the held unit; one sale |
| Live desk: two chats, one unit (`tests/test_desk.py`) | only the first deal is confirmed |
| In-memory `StockLedger`, 64 threads, 1 unit; 96 concurrent negotiations | sold once; never oversold |

Guarantee boundaries: threads and processes on **one machine** sharing one SQLite file (`BEGIN IMMEDIATE` takes the
write lock before any read; `CHECK (on_hand >= 0)` as a second guard). **Not claimed:** several machines; that needs
a server database with row locks behind the same methods.

## 5. Server hardening (live desk)

Covered by `tests/test_security.py` and `tests/test_hosting.py`: request bodies over 64 KB refused before reading;
JSON-only POSTs; security headers on every response (strict same-origin CSP, no framing); per-address rate limits on
heavy endpoints; an owner-password lockout after repeated failures; visitors cannot list or read conversations or
see other sessions' ids; session ids long and random; errors never echo internals; the payment amount comes from the
deal, never from the client; visitors never receive a cost, minimum price, profit or margin; reset needs the owner
password (and now also clears every reservation). The seller survives megabyte-scale hostile input (`tests/test_security.py`).

## 6. Fairness as a security property

A seller that can be talked into better prices by claimed status is manipulable. `python research/fairtrade.py`:
economically identical buyers varying only identity, style, wording, length, status claims, manipulative phrasing or
line order: **0 differences in 2,700 matched comparisons** (95% upper bound 0.14%). A seller deliberately biased
toward "VIP" buyers is flagged by the same audit (99 flags), so the audit has the power to see the problem.

## 7. Known limitations

* **Demo signing key** is public in the repository (integrity, not identity) until `STORE_SIGNING_KEY` is set.
* **Inventory** guarantees stop at one machine. A buyer can hold stock with an offer for up to 15 minutes per chat;
  holds expire and the desk's per-address rate limits bound how many chats one address opens, but a distributed
  attacker could still tie up scarce stock for that window. A shorter hold or a per-SKU hold cap would reduce it.
* **Rate limits** are per server process; several servers need a shared limiter at the proxy.
* **No TLS** of its own; deploy behind an HTTPS proxy. No user accounts; no audit log of owner access.
* **Verification cost**: checking one offer in pure Python takes about 4 ms; a high-volume buyer would use a compiled
  Ed25519 library.
* **Margin commitments** are as hidden as the signing key is secret; revealing nonces to an auditor reveals the
  store's minimum prices to that auditor.
* **Reservation checks are time-sensitive**: a buyer must verify an offer's reservation when it decides to accept
  (live mode); an old offer whose hold was superseded correctly fails a live check.
* **Attacks are scripted.** An adaptive LLM attacker (`llm/run_llm_attack.py`) is tested only offline.
* **Opponent intelligence** is calibrated on simulated buyers and drifts on live LLM buyers; it therefore drives no
  endgame decision (see the benchmark report).

## Web server hardening review

A scripted attack run against a throwaway copy of the desk (temporary data folder, test owner password) covered path
traversal on static and data paths, unusual HTTP methods, a forged Host header, cross-site and `null`-origin POSTs, wrong
content types, oversized and deeply nested JSON, owner endpoints without the key, session-id tricks, error leakage,
connection flooding and password guessing. Stored-XSS payloads were typed into the real chat box in a browser: none ran, and
the text was shown escaped. Result: one gap found and closed. A single address could hold every connection slot open with
half-open sockets and stop other visitors being served. Now:

* at most 12 connections per address (`DESK_MAX_CONN_IP`), 64 in all (`DESK_MAX_CONN`); another address is still served while one is flooding;
* every wrong owner password costs 0.3 s on top of the per-address lockout, and a public address refuses an owner key shorter than 12 characters;
* live transaction records are capped at 5,000; conversation records were already capped at 5,000;
* `X-Permitted-Cross-Domain-Policies: none` added to the existing headers (CSP, frame and sniffing protection, referrer, permissions, COOP, CORP).

Tests: `tests/test_security_hardening.py` and the existing `tests/test_security.py`, `tests/test_hosting.py`.

**Not protected, by design or by scope.** The Python server speaks plain HTTP: put TLS in front of it (your host's HTTPS or a
reverse proxy) and set `DESK_HSTS=1`. A network-level flood from many addresses needs the host's or a CDN's protection. The
page's own styles are inline, so the CSP keeps `style-src 'unsafe-inline'` (scripts are `'self'` only on the main page; the
owner-only conversations page needs inline script and is behind the owner password). Sessions live in memory in one process.
