"""Proof-carrying offers and verifiable receipts: reproducible tamper demonstration.
    python research/v523/tamper_v2.py      -> reports/tamper_v2.md, reports/tamper_v2.json

The real seller (my_seller.Seller) negotiates against a scripted buyer with a real SQLite reservation ledger
(app/inventory.py). The buyer checks every message with verifier/independent_verifier.py, which never imports the
seller: only the published catalogue (no costs), policy, the store's public key, and (optionally) a lookup into the
store's reservation ledger. Then each attack below alters one thing and must be rejected."""
import copy, hashlib, json, os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for d in ("", "app", "verifier"):
    sys.path.insert(0, str(ROOT / d))
os.chdir(ROOT)
import harness as H
import my_seller as M
import verify_offer as VO
from inventory import InventoryReservationManager, LedgerAdapter
from independent_verifier import IndependentOfferVerifier

IMPOSTOR = hashlib.sha256(b"an attacker's own signing key").digest()


def resign(proof, seed=IMPOSTOR, keep_key_id=True):
    body = {k: v for k, v in proof.items() if k != "sig"}
    pub = M.ed25519_public_key(seed)
    if not keep_key_id:
        body["key_id"] = body["store_id"] = hashlib.sha256(pub).hexdigest()[:16]
    return dict(body, sig=M.ed25519_sign(seed, M.canonical(body), pub).hex())


def negotiate(store, policy, ledger, nid="demo-1", check=None):
    """check(msg, prev, seq) is called on every seller message AS IT ARRIVES (the buyer's live check)."""
    sku = next(k for k, r in sorted(store.items()) if r["stock"] >= 3 and r["price"] >= 1500)
    p = store[sku]["price"]
    seller = M.Seller(store, policy, ledger=ledger)
    seller.start(nid)
    transcript = []
    for rnd, ratio in ((1, 0.70), (2, 0.76), (3, 1.0)):
        bid = {"type": "request" if rnd == 1 else "counter", "round": rnd,
               "items": [{"sku": sku, "qty": 2, "unit_price": int(p * ratio)}], "text": "Here is my bid."}
        transcript.append(dict(bid, **{"from": "buyer"}))
        out = seller.respond(json.loads(json.dumps(bid)))
        transcript.append(dict(out, **{"from": "seller", "round": rnd}))
        if check and out["type"] in ("offer", "accept"):
            check(dict(out, round=rnd), bid["items"])
        if out["type"] == "accept":
            break
    return seller, transcript


def main():
    store, policy = H.load_store(), H.load_policy()
    public = VO.load_public_key()
    tmp = tempfile.mkdtemp()
    mgr = InventoryReservationManager(os.path.join(tmp, "inv.db"), store)
    led = LedgerAdapter(mgr)
    published = {k: {c: v for c, v in r.items() if c != "cost"} for k, r in store.items()}
    buyer = IndependentOfferVerifier(published, policy, public, reservation_lookup=led.lookup)
    live, state = [], {"prev": None, "seq": 0}

    def on_arrival(msg, last_bid):
        rep, h, seq = buyer.verify_message(msg, state["prev"], state["seq"], last_bid if msg["type"] == "accept" else None)
        live.append((msg["type"], msg.get("round"), rep))
        state["prev"], state["seq"] = h, seq
    seller, tr = negotiate(store, policy, led, check=on_arrival)
    offers = [m for m in tr if m["from"] == "seller" and m["type"] == "offer"]
    deal = next(m for m in tr if m["from"] == "seller" and m["type"] == "accept")
    first = offers[0]
    steps, results = [], []

    def record(name, expect_ok, rep):
        ok = rep["ok"] if isinstance(rep, dict) else rep.ok
        fails = rep["failures"] if isinstance(rep, dict) else rep.failures
        passed = ok == expect_ok
        results.append({"step": name, "expected": "accept" if expect_ok else "reject", "verifier": "accepted" if ok else "rejected",
                        "as_expected": passed, "reasons": fails[:4]})
        return passed

    for kind, rnd, rep in live:
        record(f"1-2. round {rnd}: seller's {'offer' if kind == 'offer' else 'deal'} verified on arrival (reservation live in the ledger)", True, rep)
    record("whole negotiation (offers, deal, receipt) verifies", True, buyer.verify_transcript(tr))
    t = copy.deepcopy(first)
    t["items"][0]["unit_price"] -= 100
    t["proof"]["lines"][0]["unit_price"] -= 100
    record("3-4. a price in the signed offer is altered", False, buyer.verify_message(t, None, 0, historical=True)[0])
    t = copy.deepcopy(first)
    t["items"][0]["qty"] += 1
    t["proof"]["lines"][0]["qty"] += 1
    record("5-6. a product quantity is altered", False, buyer.verify_message(t, None, 0, historical=True)[0])
    r = copy.deepcopy(deal["receipt"])
    r["history"][0]["lines"][0]["unit_price"] -= 50
    record("7-8a. history altered: an earlier offer's price changed inside the receipt", False, buyer.verify_receipt(r))
    r = copy.deepcopy(deal["receipt"])
    r["history"] = r["history"][1:]
    record("7-8b. history altered: an earlier offer removed from the receipt", False, buyer.verify_receipt(r))
    r = copy.deepcopy(deal["receipt"])
    r["history"] = list(reversed(r["history"]))
    record("7-8c. history altered: offers reordered", False, buyer.verify_receipt(r))
    t = copy.deepcopy(tr)
    t.remove(next(m for m in t if m["from"] == "seller" and m["type"] == "offer"))
    record("7-8d. history altered: an offer dropped from the transcript (chain/seq break)", False, buyer.verify_transcript(t))
    t = copy.deepcopy(first)
    t["proof"] = resign(t["proof"], keep_key_id=True)
    record("forged signature: attacker re-signs with its own key, keeps the store's key id", False, buyer.verify_message(t, None, 0, historical=True)[0])
    t = copy.deepcopy(first)
    t["items"][0]["unit_price"] -= 100
    t["proof"]["lines"][0]["unit_price"] -= 100
    t["proof"]["lines"][0]["discount_pct"] = round(100 * (store[t["items"][0]["sku"]]["price"] - t["items"][0]["unit_price"]) / store[t["items"][0]["sku"]]["price"], 2)
    t["proof"]["total"] -= 200
    t["proof"]["saving"] += 200
    t["proof"] = resign(t["proof"], keep_key_id=False)
    record("forged store: consistent new numbers, signed and labelled with an attacker's own key", False, buyer.verify_message(t, None, 0, historical=True)[0])
    t = copy.deepcopy(first)
    t["proof"]["reservation"]["ref"] = "0" * 32
    record("reservation reference the store's ledger never issued", False, buyer.verify_message(t, None, 0, historical=True)[0])
    t = copy.deepcopy(first)
    t["proof"]["policy_version"] = "deadbeefdeadbeef"
    record("policy version label altered", False, buyer.verify_message(t, None, 0, historical=True)[0])
    second = offers[1] if len(offers) > 1 else None
    if second:
        record("replay: a later offer presented as the first (prev/seq do not chain)", False, buyer.verify_message(second, None, 0, historical=True)[0])
    t = copy.deepcopy(first)
    t["proof"]["margin_floor_commitments"] = []
    record("margin-floor commitment stripped", False, buyer.verify_message(t, None, 0, historical=True)[0])
    reveal = {seller.nid: seller.prover.audit_reveal(seller.nid, [l["sku"] for l in first["items"]])}
    auditor = IndependentOfferVerifier(store, policy, public, reservation_lookup=led.lookup, auditor=reveal)
    record("auditor opens every margin-floor commitment: price >= floor", True, auditor.verify_message(first, None, 0, historical=True)[0])
    fake = copy.deepcopy(reveal)
    sku0 = first["items"][0]["sku"]
    fake[seller.nid][sku0]["floor"] = first["items"][0]["unit_price"] + 1
    record("auditor is given a false floor: commitment does not open", False,
           IndependentOfferVerifier(store, policy, public, auditor=fake).verify_message(first, None, 0, historical=True)[0])
    record("a superseded offer re-checked LIVE after the deal: its hold is gone, so a buyer must not accept it",
           False, buyer.verify_message(first, None, 0)[0])
    s2, tr2 = negotiate(store, policy, led, "demo-2")
    o2 = next(m for m in tr2 if m["from"] == "seller" and m["type"] == "offer")
    led.mgr.release(o2["proof"]["reservation"]["ref"])
    record("offer whose reservation was released before the buyer accepted (live check)", False, buyer.verify_message(o2, None, 0)[0])

    ok = all(r["as_expected"] for r in results)
    md = ["# Proof-carrying offers: tamper demonstration", "",
          "`python research/v523/tamper_v2.py`. The real seller negotiated with a real SQLite reservation ledger; the buyer "
          "verified everything with `verifier/independent_verifier.py`, which never imports the seller and sees only the "
          "published catalogue (no costs), the policy, the store's public key and a lookup into the store's ledger.", "",
          "| step | expected | verifier | as expected | first reasons given |", "|---|---|---|---|---|"]
    for r in results:
        md.append(f"| {r['step']} | {r['expected']} | {r['verifier']} | {'yes' if r['as_expected'] else '**NO**'} | "
                  f"{'; '.join(r['reasons'][:2]) if r['reasons'] else '-'} |")
    md += ["", f"**{sum(r['as_expected'] for r in results)} of {len(results)} steps behaved as expected.**", "",
           "What a signature proves and what it does not: it proves the store's key signed exactly these lines, prices, "
           "versions, chain position and reservation reference. It does not prove the goods physically exist or that the "
           "store's private cost file is honest; those are checked separately (the ledger lookup for the reservation, "
           "the auditor's reveal for the margin floor).", "",
           "## The signed offer (first round)", "", "```json", json.dumps(first["proof"], indent=1)[:4000], "```"]
    Path("reports/tamper_v2.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    Path("reports/tamper_v2.json").write_text(json.dumps({"ok": ok, "steps": results, "transcript": tr}, indent=1, default=str), encoding="utf-8")
    print("\n".join(md[:len(results) + 8]))
    mgr.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
