# Proof-carrying offers: live judge demonstration

`python research/judge_proof_demo.py` (add `--interactive` to let the judge type the changes). The verifier is `verifier/independent_verifier.py`, holding only the store's public key and the published catalogue.

| step | what happens | result |
|---|---|---|
| 1 | QuidCraft generates a signed offer. | Negotiation neg-001, round 1: 1 x Zentrail Surge Running Shoes, White at Rs 5,999. Signature 08b91583ea797edbf70deb7e... (Ed25519, key id 98987c855ed0c19b).  |
| 2 | A separate buyer verifier checks the offer (public key + published catalogue only). | PASS  |
| 3 | The judge changes the quoted price of Zentrail Surge Running Shoes, White: Rs 5,999 -> Rs 5,899. |   |
| 4 | The verifier rejects it. | REJECTED: prices: matches: signed lines differ from the offer's items. Also editing the signed copy inside the proof: REJECTED: signature: signature: invalid for the store's public key; policy: discount: S095 discount_pct is wrong; prices: arithmetic: totals do not add up  |
| 5 | The judge changes the quantity of Zentrail Surge Running Shoes, White: 1 -> 2. |   |
| 6 | The verifier rejects it. | REJECTED: prices: matches: signed lines differ from the offer's items. Also editing the signed copy inside the proof: REJECTED: signature: signature: invalid for the store's public key; policy: stock: S095 qty 2 above published stock; prices: arithmetic: totals do not add up  |
| 7 | The original offer and the final signed receipt still pass verification. | original offer: PASS; receipt for the deal (3 signed offers chained): PASS  |

**What the signature proves, and what it does not.** It proves integrity (nothing in the signed offer changed after signing) and authenticity relative to a trusted key (it was signed by the holder of the store's private key). It does not prove the goods physically exist, that the key was not stolen, or that the published key belongs to the real store: those rest on key management and, for stock, on the store's reservation ledger, which a buyer can query separately.

All seven steps behaved as stated: **yes**.
