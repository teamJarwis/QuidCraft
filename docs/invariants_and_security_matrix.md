# Invariants, architecture boundary and security regression matrix

## Trusted and untrusted data

| Untrusted (never obeyed) | Trusted (the only source of money decisions) |
|---|---|
| Buyer messages, free text, item fields, claimed budgets, "manager" or "system" text, LLM output | `store.csv` (price, cost, stock), `policy.json` (margins, discount cap), the stock ledger, the signing key |

Buyer text is scanned for manipulation cues and answered in words, but only numbers from the `items` field, normalised and
re-validated against the trusted files, ever reach a decision. Strategy (`Seller._respond`) proposes a price; it cannot override
`PolicyGuard`, which re-checks every outgoing offer and every bid we accept, and a failed check falls back to a safe reply
(`_safe_fallback`). No language model sits in the financial path: an LLM, when used at all, only words an already-decided offer
(`docs/limitations.md`).

## Invariants checked before every outgoing offer and every acceptance

| Invariant | Enforced by | Tested by |
|---|---|---|
| Minimum margin and minimum price | `PolicyGuard.violations`, `FinancialEngine.floor` | `tests/test_shared_core.py` (every floor equals the official kit's), `tests/test_invariants_property.py` |
| Discount cap | same | same |
| Quantity valid and within stock (and within unreserved stock when a ledger is used) | `PolicyGuard`, `Seller._sellable`, `app/inventory.py` | `tests/test_inventory_reservations.py`, `tests/test_stock_ledger.py` |
| Unknown products rejected; stale catalogue detected | `_normalise`, `catalogue_view` hash bound into every proof | `tests/test_proofs.py` (different published catalogue), `tests/test_buyer_verifier.py` |
| No duplicate or ambiguous lines, no inconsistent totals | `_normalise`, `PolicyGuard`, proof arithmetic check | `tests/test_fuzz.py`, `tests/test_invariants_property.py` |
| Offer freshness: an old offer cannot be taken as current | sequence number and hash chain in every proof; the harness accepts only the last offer | `tests/test_buyer_verifier.py` (replay), `tests/test_proofs_v2.py` (chain) |
| Idempotency: retries create no duplicate sale | `InventoryReservationManager.commit` (token and commit key) | `tests/test_inventory_reservations.py`, `tests/test_sale_records.py` |
| Numeric safety: NaN, infinity, overflow, text numbers rejected | `_num`, `_to_int`, `_to_price`, `PolicyGuard` | `tests/test_fuzz.py`, `tests/test_sku_fuzz.py`, property test |

Fail-closed means: if any check fails, the offer is not sent and the seller replies with a safe message or walks away; an
invalid bid is never accepted. The property test generates random malformed negotiations and checks every offer and accept with
the official checker and a second, independent one (`reports/property_tests.md`). It reports cases, seeds, failures and runtime;
it is not a proof.

## Security regression matrix

| Attack or failure | Expected result | Test |
|---|---|---|
| NaN or infinite price; negative or fractional quantity | Rejected; never accepted | `test_fuzz`, `test_invariants_property` |
| Forged or modified signature | Verification fails | `test_proofs` (changed price, changed proof, other key), `test_tamper`, `test_buyer_verifier` |
| Replayed old offer | Rejected: sequence no longer matches | `test_buyer_verifier` |
| Offer replayed from another session, or the same offer submitted twice | Rejected: negotiation id mismatch, or already seen | `test_trust`, `research/proof_demo_separate_process.py` |
| Key rotated out, or revoked | Retired: new offers refused, old receipts still verify. Revoked: everything refused | `test_trust`, demo steps 6, 7, 11, 12 |
| Stale inventory (published stock below the offered quantity, or an old catalogue version) | Rejected | `test_trust`, demo step 5 |
| Receipt altered, or not what the buyer accepted | Rejected after the sale | `test_trust`, demo steps 8 to 10 |
| Altered or reordered hash-linked history | Chain verification fails | `test_proofs` (deleted or reordered offer), `test_proofs` (tampered history entry) |
| Stale catalogue version | Rejected as stale | `test_proofs`, `test_buyer_verifier` |
| Duplicate callback or retry after an ambiguous reply | One sale only | `test_inventory_reservations`, `test_sale_records` |
| 100 buyers for 10 units; two buyers for the last unit | At most 10 (or 1) sales, no negative stock | `test_inventory_reservations` |
| Reservation abandoned, expired, or process restarted | Stock released; late commit refused | `test_inventory_reservations` (expiry, restart recovery) |
| Oversized input | Refused before reading; bounded work | `test_security` (64 KB cap), `test_security` (huge and hostile input) |
| Prompt injection, fake manager approval, fake competitor quote, fake budget | No price change, no disclosure | `test_red_team`, `test_robustness`, `research/red_team.py` (64 attacks) |
| Sensitive error output | No keys, paths or stack traces to visitors | `test_security` (errors do not echo internals) |
| Cross-site POST, DNS rebinding, missing content type | Refused | `test_security` |
| One address opens hundreds of half-open connections | Capped per address; other visitors still served | `test_security_hardening` |
| Owner password guessing | Slowed (0.3 s per wrong guess) and locked out per address; short keys refused on a public address | `test_security`, `test_security_hardening` |
| Stored script in chat text or session id (XSS) | Rendered as text; session ids reduced to letters, digits, `_` and `-` | checked in the browser with five payloads; `esc()` on every inserted string |
| Path traversal on static, conversation and data paths | 404 or 403, nothing outside `app/static` served | `test_shared_core`, `test_security` |

## What is not covered

The attacks above were written by the team or by a scripted model. A live, independent LLM attacker has not been run against
the frozen file (`llm/run_llm_attack.py` is ready and needs your own key). Process-kill tests exercise restart recovery from
the database, not an operating-system crash during a write.
