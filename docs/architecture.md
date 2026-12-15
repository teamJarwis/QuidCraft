# QuidCraft architecture

QuidCraft is one competition seller (`my_seller.py`, standard library only, the official `Seller` interface) plus the
live desk that reuses its classes (`app/server.py`), a transactional inventory service (`app/inventory.py`) and an
independent verifier (`verifier/`). This document describes the current release: what each component does, how a
message flows through them, which component has the final word on money, and how stock moves.

## 1. One rule above everything

**Only deterministic code sets a price, and every price passes the same policy check before it leaves.**

`FinancialEngine` computes every floor, line price and total; `PolicyGuard` re-checks every outgoing offer and every
bid we accept; `TextGuard` checks every sentence for numbers, scarcity, pressure and fees. Everything added in this
release (opponent intelligence, the bundle optimizer, the reservation ledger, the proof schema, the fairness audit)
sits *beside* that path: it may choose between options the engine has already made legal, or describe them, never
produce a number of its own. An LLM, where one is used at all (the optional advisor in `llm/`), only writes words.

## 2. Components

| Component | File | Role | Can it change a price? |
|---|---|---|---|
| `FinancialEngine` | `my_seller.py` | per-SKU floor = max(margin floor, discount floor), line pricing, basket totals | **sets** every price |
| `PolicyGuard` | `my_seller.py` | independent re-check: stock, margin, max discount, list price, malformed/duplicate lines | blocks |
| `TextGuard` | `my_seller.py` | every outgoing sentence: only supportable numbers, no scarcity, pressure or fees | blocks text |
| Strategy (`Seller._respond`) | `my_seller.py` | concession curve fit, optimal stopping, reciprocity, fake-budget and retreat defences | chooses a stance; engine prices it |
| `OpponentIntelligence` | `research/opponent_model.py` (analysis tool; not used by the seller to decide) | calibrated P(accept), P(exit), concession/instability/stagnation/basket-change signals, for offline analysis | no: no decision use held up on held-out seeds, so the seller does not carry it |
| `AdaptiveBundleOptimizer` | `my_seller.py` | ranks combo side offers by P(take) x incremental profit; offers the best only above a threshold | no (every candidate priced by the engine, checked by the guard) |
| `ComboPlanner` | `my_seller.py` | previous combo rule; fallback when no bundle model; used by the live desk | no |
| `BasketReconciliationEngine` | `my_seller.py` | keeps the original and revised baskets with their own economics; offers the original only as a separate, optional, signed `alternative` | no (priced by the engine, checked by the guard) |
| `CatalogueMatcher` | `my_seller.py` | strict code and name matching (in `items` and free text) with quantities; ambiguous -> ask | no |
| Substitutes (`Seller._substitute`) | `my_seller.py` | closest in-stock product in the same category for one we cannot supply; labelled, buyer must accept or bid | chooses a product; engine prices it |
| `AdaptiveOpeningStrategy` | `my_seller.py` | conservative / competitive / aggressive / adaptive openings; shipped rule: open at 85% of the range when the buyer's first raise is >= 3% of list and still below our minimum | chooses a stance; engine prices it |
| `NoiseAdaptiveNegotiator` | `my_seller.py` | robust bid, reversal/MAD noise classification with confidence; final-round rule for noisy buyers only | no (switch off: failed held-out test) |
| `OfferProof` (`ProofCarryingOffer`, `VerifiableCommerceReceipt`) | `my_seller.py` | Ed25519-signed offers, chain, sequence numbers, version ids, margin-floor commitments, reservation references, receipts | no |
| `StockLedger` | `my_seller.py` | in-memory atomic holds for several `Seller` threads in one process | no |
| `InventoryReservationManager`, `ReservationToken`, `LedgerAdapter` | `app/inventory.py` | SQLite transactional reservations: reserve, commit (idempotent), release, expiry, recovery, audit | no |
| `IndependentOfferVerifier` | `verifier/independent_verifier.py` | what a buyer or auditor can check, from published data only | no (outside the seller) |
| `FairTradeAuditor` | `research/fairtrade.py` | matched-buyer audit with a biased-seller negative control | no (outside the seller) |

## 3. One buyer message, end to end

```
 buyer JSON ──► Seller.respond()  (never raises; any fault -> safe fallback message)
                 │
                 ├─ normalise items (case, "1,999", 1.0) ─ unknown SKUs / malformed lines dropped
                 ├─ manipulation cues, stock questions  ─► change WORDS only, never numbers
                 ├─ basket: follow narrowing, never expand; record BasketChange {added, removed, qty}
                 │          only-unavailable request -> say so, offer nothing the buyer dropped
                 ├─ bid history: bid_log, retreats, stagnation, robust bid      (OpponentIntelligence signals)
                 ├─ strategy: fit concession curve -> optimal stopping (hazard) -> stance
                 │          [switch, off by default] last-round EV decision from calibrated P(accept)/P(exit)
                 ├─ FinancialEngine prices every line at that stance (floor <= price <= list)
                 ├─ PolicyGuard.violations(items) ── any? -> safe fallback, nothing illegal is sent
                 ├─ TextGuard.ok(text) ── fails? -> plainer wording, then a fixed safe sentence
                 ▼
               out = offer | accept | walk_away | message
                 ├─ ledger (if any): hold stock for an offer / commit on accept / release on walk-away
                 ├─ OfferProof: sign {lines, totals, checks, hashes, seq, prev, versions, commitments, reservation}
                 │              accept -> also a VerifiableCommerceReceipt over the whole chain
                 ├─ AdaptiveBundleOptimizer: optional `combo` side offer (separate field, own signed proof)
                 └─ BasketReconciliationEngine: after a removal, optional `alternative` = original basket (own signed proof)
```

The `items` and `text` of an offer are never altered by the combo; a buyer takes a combo only by bidding exactly its
lines at or above its prices, and that bid still passes `PolicyGuard` before it is accepted.

## 4. Opponent intelligence and decisions

**This model lives in `research/opponent_model.py`, not in the seller.** Three ways of letting it decide (final-offer gate,
last-round rescue, calibrated stopping) were tested and none held up on held-out seeds, so the seller does not use it. The
section below describes the model as an analysis tool.

`OpponentIntelligence.features()` is the single feature function used both when the models were fitted
and at run time, so there is no train/serve skew. Features are economic only (bids,
step sizes, rounds, retreats, stagnation, basket changes, opening versus floor, our own offer movement); no text,
name or identity feature exists, which is what makes the FairTrade result hold by construction.

Two calibrated models (L2 logistic regression with an isotonic calibration map; coefficients embedded as numbers):

* P(buyer accepts our offer at its next turn): out-of-sample Brier skill +0.49, AUC 0.91;
* P(buyer walks away at its next turn): Brier skill about 0, AUC 0.71 on bots, and badly low on recorded live LLM
  buyers (predicts 2% per offer, observed 15%).

Decision use is gated by evidence: a calibrated hazard in place of
the hand-set one lost points (and would mis-model live LLM buyers); a last-round expected-value rescue helped on the
tuning seeds but not on the held-out seeds, so it ships **off**. The calibrated probabilities are reported read-only
to the owner's dashboard (`predict_buyer()["calibrated"]`). Where acceptance prediction *does* drive a decision is
the bundle optimizer, whose own acceptance model is validated on seeds and a buyer specification it never saw.

## 5. Bundles

For the offer on the table, `AdaptiveBundleOptimizer` enumerates add-ons (complementary category first, in stock,
12-130% of the basket's list price) at seven combined-discount levels. Each candidate is priced line by line by
`ComboPlanner.lines_for_total` (every unit between its own floor and list price) and must pass `PolicyGuard`; its
stated discount is rounded down so it is never overstated. It must earn strictly more profit than the plain offer.
A two-stage search ranks all candidates on their target totals (cheap), then prices and checks the top six exactly;
this reproduces the full search's choices on the tuning seeds. The best candidate is offered only if
P(take) x extra profit >= Rs 5.

## 6. Inventory: lifecycle and guarantees

```
            reserve(holder, lines)                 commit(token)            
 AVAILABLE ───────────────────────► RESERVED ─────────────────────► COMMITTED   (stock decremented once)
                                       │  release(token) / walk-away
                                       ├────────────────────────────► RELEASED  (units free again)
                                       │  expires_at passed
                                       └────────────────────────────► EXPIRED   (free at once; marked by expire_stale)
```

* **Atomicity.** Every state change runs in one SQLite `BEGIN IMMEDIATE` transaction: the write lock is taken before
  stock is read, so two writers can never both see the same free unit. `CHECK (on_hand >= 0)` is a second guard.
* **Holds.** A negotiation holds exactly one basket: the offer it is showing. A new offer replaces its old hold.
  Free stock = on hand minus other negotiations' live holds.
* **Commits.** Only a commit consumes stock; it is idempotent (the same token, or the same `commit_key`, returns
  `ALREADY_COMMITTED` and changes nothing). The live desk confirms a sale to the buyer only after the commit succeeds.
* **Expiry and recovery.** Expired holds stop counting immediately, without any sweep; `recover()` at server start
  releases holds whose chat sessions died with the previous process.
* **Audit.** `audit()` re-derives every SKU's stock from the catalogue and committed sales and reports mismatches.

Where these guarantees hold: threads and **processes on one machine** sharing one database file (tested with four
OS processes and 100 buyers). Not claimed: several machines; that needs a server database with row locks behind the
same methods. The official harness runs without any ledger (fixed stock, as the rules define); the score is unchanged.

The live desk (`app/server.py`) now uses this manager for every chat: it holds the offer's stock on each reply,
commits on a deal, releases on walk-away, prune and reset. `data/inventory.json` remains as a published mirror of
committed stock (deleting it resets the store, as before), so existing deployments and the dashboard are unchanged.

Voice mode (`app/static/jarvis.js`) is a browser front end to the same chat: speech is recognised by the browser,
sent through `/api/chat` like typed text, and the reply is spoken back. It holds no prices or rules of its own, so
every spoken offer passes the same policy guard and is signed the same way. While it speaks it keeps listening, and
words that are not its own echo stop it mid-sentence.

## 7. Proofs, receipts and verification

Every offer and deal carries a signed proof (Ed25519, pure-Python implementation, verified independently). The
schema-2 body keeps every schema-1 field, so older verifiers still verify it, and adds:

| Field | What a buyer can check with published data | What it does not prove alone |
|---|---|---|
| `schema`, `store_id`, `policy_version`, `catalogue_version` | names the store key and the exact policy and catalogue (prefixes of the signed SHA-256 hashes) | that the published files are the store's real ones (that is what publishing them means) |
| `lines`, `total`, `list_total`, `saving`, `fees` = 0 | arithmetic, list prices, max discount, stock ceiling | physical stock |
| `margin_floor_commitments` | a binding, signed commitment per line | the floor itself: hidden (HMAC nonce under the signing key); an auditor given `audit_reveal()` opens it and checks price >= floor |
| `reservation` | a reference, units held, state; with the store's ledger lookup: that it is live (offer) or committed (deal) | without the lookup: only that the store *claims* a hold |
| `seq`, `prev` | position and continuity of the negotiation chain | |
| receipt: `history`, `history_root`, `history_length` | every past proof re-verified, chain unbroken, root matches | |

`IndependentOfferVerifier` distinguishes a *live* check (a buyer deciding to accept now: the hold must be live) from
a *historical* check (auditing a finished negotiation: superseded holds are expected to be released).

## 8. Fairness

Prices depend only on the basket, the catalogue/policy and the buyer's numeric bids and their timing. The FairTrade
audit plays matched buyers whose economics are byte-identical and varies only irrelevant attributes (identifier,
style, wording, length, status claims, manipulative phrasing, line order); any divergence is a violation. A seller
deliberately biased toward "VIP" buyers is caught by the same audit (negative control).

## 9. Data flow for evaluation

```
TRAIN seeds 3000-3009 ──► train_oi.py / train_bundle.py ──► embedded coefficients (my_seller.py)
DEV seeds 4001-4005   ──► ablation.py / bundle_eval.py   ──► every design and threshold decision
HOLDOUT seeds 101-105 ──► confirmation of those decisions (one decision reversed here: the rescue)
held-out seeds 20001-20005 ──► canonical evidence report (run once on the frozen file, never tuned on)
official seed 0, 0-19 ──► the unmodified evaluator, as published
live LLM runs         ──► live_summary.py, by model family; mocks and fallback runs never counted
```
