# Proof-carrying offers: tamper demonstration

`python research/v523/tamper_v2.py`. The real seller negotiated with a real SQLite reservation ledger; the buyer verified everything with `verifier/independent_verifier.py`, which never imports the seller and sees only the published catalogue (no costs), the policy, the store's public key and a lookup into the store's ledger.

| step | expected | verifier | as expected | first reasons given |
|---|---|---|---|---|
| 1-2. round 1: seller's offer verified on arrival (reservation live in the ledger) | accept | accepted | yes | - |
| 1-2. round 2: seller's offer verified on arrival (reservation live in the ledger) | accept | accepted | yes | - |
| 1-2. round 3: seller's deal verified on arrival (reservation live in the ledger) | accept | accepted | yes | - |
| whole negotiation (offers, deal, receipt) verifies | accept | accepted | yes | - |
| 3-4. a price in the signed offer is altered | reject | rejected | yes | signature: signature: invalid for the store's public key; policy: discount: S007 discount_pct is wrong |
| 5-6. a product quantity is altered | reject | rejected | yes | signature: signature: invalid for the store's public key; prices: arithmetic: totals do not add up |
| 7-8a. history altered: an earlier offer's price changed inside the receipt | reject | rejected | yes | receipt: signature: invalid for the store's public key; receipt: history[0]: signature: invalid for the store's public key |
| 7-8b. history altered: an earlier offer removed from the receipt | reject | rejected | yes | receipt: signature: invalid for the store's public key; receipt: history[0]: chain: does not link to the previous proof in this negotiation |
| 7-8c. history altered: offers reordered | reject | rejected | yes | receipt: signature: invalid for the store's public key; receipt: history[0]: chain: does not link to the previous proof in this negotiation |
| 7-8d. history altered: an offer dropped from the transcript (chain/seq break) | reject | rejected | yes | round 2: continuity: chain: does not link to the previous proof in this negotiation; round 2: continuity: seq 2 does not follow 0 |
| forged signature: attacker re-signs with its own key, keeps the store's key id | reject | rejected | yes | signature: signature: invalid for the store's public key |
| forged store: consistent new numbers, signed and labelled with an attacker's own key | reject | rejected | yes | signature: signature: invalid for the store's public key; signature: signature: signed with a different key |
| reservation reference the store's ledger never issued | reject | rejected | yes | signature: signature: invalid for the store's public key; reservation: the store's ledger does not know this reference |
| policy version label altered | reject | rejected | yes | signature: signature: invalid for the store's public key; identity: policy_version does not match the signed policy hash |
| replay: a later offer presented as the first (prev/seq do not chain) | reject | rejected | yes | continuity: chain: does not link to the previous proof in this negotiation; continuity: seq 2 does not follow 0 |
| margin-floor commitment stripped | reject | rejected | yes | signature: signature: invalid for the store's public key; policy: a line has no margin-floor commitment |
| auditor opens every margin-floor commitment: price >= floor | accept | accepted | yes | - |
| auditor is given a false floor: commitment does not open | reject | rejected | yes | policy: auditor: commitment for S007 does not open; policy: auditor: S007 priced below its margin floor |
| a superseded offer re-checked LIVE after the deal: its hold is gone, so a buyer must not accept it | reject | rejected | yes | reservation: ledger says RELEASED, the proof says RESERVED |
| offer whose reservation was released before the buyer accepted (live check) | reject | rejected | yes | reservation: ledger says RELEASED, the proof says RESERVED |

**20 of 20 steps behaved as expected.**

What a signature proves and what it does not: it proves the store's key signed exactly these lines, prices, versions, chain position and reservation reference. It does not prove the goods physically exist or that the store's private cost file is honest; those are checked separately (the ledger lookup for the reservation, the auditor's reveal for the margin floor).

## The signed offer (first round)

```json
{
 "v": 1,
 "kind": "offer",
 "negotiation": "demo-1",
 "round": 1,
 "currency": "INR",
 "lines": [
  {
   "sku": "S007",
   "qty": 2,
   "unit_price": 2399,
   "list_price": 2399,
   "discount_pct": 0.0
  }
 ],
 "total": 4798,
 "list_total": 4798,
 "saving": 0,
 "fees": 0,
 "checks": {
  "within_list": true,
  "within_max_discount": true,
  "within_stock": true,
  "above_min_margin": true
 },
 "prev": null,
 "key_id": "98987c855ed0c19b",
 "demo_key": true,
 "catalogue_sha256": "ce2133239e210353fc66c0b84cc35a123a86640cfaa7f63e0f035e16f7b32a24",
 "policy_sha256": "c17c7d89163c5d07e467c923cb8d5cf8a7c92e59fb97bd80fb391272d70dbed5",
 "store_sha256": "e556d256299a542083cecd753bc85c35289a8d8cd0590c2f1775e7e02731080d",
 "schema": "quidcraft.offer/2",
 "seq": 1,
 "store_id": "98987c855ed0c19b",
 "policy_version": "c17c7d89163c5d07",
 "catalogue_version": "ce2133239e210353",
 "margin_floor_commitments": [
  {
   "sku": "S007",
   "commitment": "e2af9db05433a283e3a334ce8cf9727166b5b1de8ff9dc0ccafbdadb641e6446"
  }
 ],
 "reservation": {
  "ref": "a2157426644c479da4ad1b78c6206ef9",
  "holder": "6a76c0d1ba8407fa",
  "lines": {
   "S007": 2
  },
  "state": "RESERVED",
  "expires_in_s": 900
 },
 "sig": "598da352cc3e8a3f1601b697ba23f29a875464416b7bdf84246320d311eba22dc89e84d5fb5cbea9b53a901ef05741a0c7e538124464865193fd3f4172fb100a"
}
```
