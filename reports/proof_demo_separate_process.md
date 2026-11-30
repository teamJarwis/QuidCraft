# Proof-carrying commerce: separate buyer process

Seller and buyer are different operating-system processes. The buyer (`verifier/buyer_cli.py`) is given only the published catalogue with costs removed, the published policy, the store's key registry and the document to check. It never sees a cost, a minimum price or a private key.

| step | buyer process said | reasons | as expected |
|---|---|---|---|
| 1 genuine offer, separate buyer process | accepted | none | yes |
| 2 same offer submitted again (replay) | rejected | replay: this exact offer has already been seen | yes |
| 3 price changed in transit | rejected | prices: matches: signed lines differ from the offer's items | yes |
| 4 offer from negotiation A replayed into session B | rejected | replay: offer belongs to negotiation neg-A, not neg-B: an offer replayed from another session | yes |
| 5 offer signed against an out-of-date catalogue / stock | rejected | stale_inventory: signed against catalogue ce2133239e210353 (prices and stock as published then); the current version is 0000000000000000 | yes |
| 6 key rotation: offer under the NEW key | accepted | none | yes |
| 7 key rotation: fresh offer under the RETIRED key | rejected | key_retired: key 98987c855ed0c19b was rotated out (successor d5fee2f319c3d7ed): ask for a fresh offer | yes |
| 8 after the sale: receipt signed by the now-retired key still verifies | accepted | none | yes |
| 9 after the sale: receipt does not match what the buyer accepted | rejected | matches: the receipt's final lines are not what the buyer accepted | yes |
| 10 after the sale: receipt altered | rejected | receipt: signature: invalid for the store's public key; receipt: arithmetic: totals do not add up; receipt: matches: receipt's final lines/total differ from the last proof in its own history | yes |
| 11 revocation: offer signed by a revoked key | rejected | key_revoked: key d5fee2f319c3d7ed was revoked (signing key reported stolen): nothing it signed can be relied on | yes |
| 12 revocation: receipt signed by a revoked key | rejected | key_revoked: key d5fee2f319c3d7ed was revoked (signing key reported stolen): nothing it signed can be relied on | yes |

All steps behaved as expected: yes.

Keys here are throwaway test keys generated for the demonstration. Rotation and revocation are entries in the store's published key registry (`verifier/key_registry.json`); managed key storage and an automatic publishing channel are not built (`docs/implemented_vs_proposed.md`).
