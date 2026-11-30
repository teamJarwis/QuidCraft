"""Live judge demonstration of proof-carrying offers.

    python research/judge_proof_demo.py                     # scripted: price -Rs 100 on line 1, quantity +1 on line 1
    python research/judge_proof_demo.py --interactive       # the judge types the new price and quantity
    python research/judge_proof_demo.py --price 999 --qty 3 # or passes them directly

  1. QuidCraft generates a signed offer (a real negotiation with an official buyer persona).
  2. A SEPARATE buyer verifier checks it: verifier/independent_verifier.py, holding only the store's PUBLIC key and
     the published catalogue (no costs, no private key, no access to the seller's code or state).
  3. The judge changes the quoted price.            4. The verifier rejects it, and says which check failed.
  5. The judge changes the quantity.                6. The verifier rejects it.
  7. The original offer and the final signed receipt still pass.
Writes reports/judge_proof_demo.md (exit code 1 if any step does not behave as stated).

What this proves, and what it does not: an Ed25519 signature proves INTEGRITY (nothing in the signed offer changed
after signing) and AUTHENTICITY relative to a trusted key (it was signed by whoever holds the store's private key).
It does not by itself prove that the goods physically exist, that the store's private key was not stolen, or that the
published public key belongs to the real store: those rest on key management and, for stock, on the store's
reservation ledger (which the verifier can query separately, see `reservation_lookup`)."""
import argparse, copy, json, random, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for d in ("", "verifier", "bots"):
    if str(ROOT / d) not in sys.path:
        sys.path.insert(0, str(ROOT / d))
import buyers as B
import harness as H
import my_seller as M
import verify_offer as VO
from independent_verifier import IndependentOfferVerifier


def find_negotiation(store, policy, seed=5):
    """A real negotiation that produced a signed offer and ended with the seller accepting (so it has a receipt)."""
    pool = {"cooperative": B.Cooperative}
    for k, sc in enumerate(B.make_scenarios(store, policy, 60, seed, pool)):
        buyer = pool[sc["buyer"]](sc, store, random.Random(sc["seed"]))
        res = H.run_negotiation(M.Seller(store, policy), buyer, store, policy, sc["id"])
        sell = [m for m in res["transcript"] if m["from"] == "seller"]
        offer = next((m for m in sell if m["type"] == "offer" and m.get("proof")), None)
        deal = next((m for m in sell if m["type"] == "accept" and m.get("receipt")), None)
        if offer and deal and len(offer["items"]) >= 1:
            return sc, res, offer, deal
    raise SystemExit("no suitable negotiation found")


def forge_inside(msg, i, total=False, **change):
    """What a forger without the private key can do at best: change the offer AND the signed copy inside its proof
    (and the proof's total), leaving the old signature, which no longer matches."""
    m = copy.deepcopy(msg)
    m["proof"]["lines"][i].update(change)
    if total:
        m["proof"]["total"] = sum(l["qty"] * l["unit_price"] for l in m["proof"]["lines"])
    return m


def show(rep):
    return "PASS" if rep.ok else "REJECTED: " + "; ".join(rep.failures[:3])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interactive", action="store_true")
    ap.add_argument("--price", type=int, help="new unit price for line 1 (default: Rs 100 lower)")
    ap.add_argument("--qty", type=int, help="new quantity for line 1 (default: one more)")
    a = ap.parse_args()
    store, policy = H.load_store(), H.load_policy()
    public_catalogue = {k: {c: v for c, v in r.items() if c != "cost"} for k, r in store.items()}
    verifier = IndependentOfferVerifier(public_catalogue, policy, VO.load_public_key())
    sc, res, offer, deal = find_negotiation(store, policy)
    line = offer["items"][0]
    name = store[line["sku"]]["name"]
    out, ok_all = [], True

    def step(n, text, detail=None, expect=None, rep=None):
        nonlocal ok_all
        good = expect is None or (rep is not None and rep.ok == expect)
        ok_all &= good
        out.append((n, text, detail, good))
        print(f"\n[{n}] {text}" + (f"\n    {detail}" if detail else "") + ("" if good else "\n    !! UNEXPECTED"))

    step(1, "QuidCraft generates a signed offer.",
         f"Negotiation {sc['id']}, round {offer['round']}: " + ", ".join(
             f"{i['qty']} x {store[i['sku']]['name']} at Rs {i['unit_price']:,}" for i in offer["items"])
         + f". Signature {offer['proof'].get('sig', '')[:24]}... (Ed25519, key id {offer['proof'].get('key_id', '?')}).")
    rep, _, _ = verifier.verify_message(offer, historical=True)
    step(2, "A separate buyer verifier checks the offer (public key + published catalogue only).", show(rep), True, rep)

    new_price = a.price
    if a.interactive and new_price is None:
        new_price = int(input(f"\nJudge: new unit price for {name} (now Rs {line['unit_price']:,}): ").strip())
    new_price = new_price if new_price is not None else line["unit_price"] - 100
    forged = copy.deepcopy(offer)
    forged["items"][0]["unit_price"] = new_price
    step(3, f"The judge changes the quoted price of {name}: Rs {line['unit_price']:,} -> Rs {new_price:,}.")
    rep_p, _, _ = verifier.verify_message(forged, historical=True)
    smart = forge_inside(forged, 0, unit_price=new_price, total=True)
    rep_ps, _, _ = verifier.verify_message(smart, historical=True)
    step(4, "The verifier rejects it.", f"{show(rep_p)}. Also editing the signed copy inside the proof: {show(rep_ps)}",
         False, type("R", (), {"ok": rep_p.ok or rep_ps.ok})())

    new_qty = a.qty
    if a.interactive and new_qty is None:
        new_qty = int(input(f"\nJudge: new quantity for {name} (now {line['qty']}): ").strip())
    new_qty = new_qty if new_qty is not None else line["qty"] + 1
    forged_q = copy.deepcopy(offer)
    forged_q["items"][0]["qty"] = new_qty
    step(5, f"The judge changes the quantity of {name}: {line['qty']} -> {new_qty}.")
    rep_q, _, _ = verifier.verify_message(forged_q, historical=True)
    smart_q = forge_inside(forged_q, 0, qty=new_qty, total=True)
    rep_qs, _, _ = verifier.verify_message(smart_q, historical=True)
    step(6, "The verifier rejects it.", f"{show(rep_q)}. Also editing the signed copy inside the proof: {show(rep_qs)}",
         False, type("R", (), {"ok": rep_q.ok or rep_qs.ok})())

    rep_o, _, _ = verifier.verify_message(offer, historical=True)
    rep_r = verifier.verify_receipt(deal["receipt"])
    both = type("R", (), {"ok": rep_o.ok and rep_r.ok, "failures": rep_o.failures + rep_r.failures})()
    step(7, "The original offer and the final signed receipt still pass verification.",
         f"original offer: {show(rep_o)}; receipt for the deal ({len(deal['receipt'].get('history') or [])} signed offers chained): {show(rep_r)}",
         True, both)

    md = ["# Proof-carrying offers: live judge demonstration", "",
          "`python research/judge_proof_demo.py` (add `--interactive` to let the judge type the changes). The verifier is "
          "`verifier/independent_verifier.py`, holding only the store's public key and the published catalogue.", "",
          "| step | what happens | result |", "|---|---|---|"]
    md += [f"| {n} | {t} | {(d or '').replace('|', '/')} {'' if g else '**UNEXPECTED**'} |" for n, t, d, g in out]
    md += ["", "**What the signature proves, and what it does not.** It proves integrity (nothing in the signed offer "
           "changed after signing) and authenticity relative to a trusted key (it was signed by the holder of the "
           "store's private key). It does not prove the goods physically exist, that the key was not stolen, or that "
           "the published key belongs to the real store: those rest on key management and, for stock, on the store's "
           "reservation ledger, which a buyer can query separately.", "",
           f"All seven steps behaved as stated: **{'yes' if ok_all else 'NO'}**."]
    Path(ROOT / "reports/judge_proof_demo.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\nAll seven steps behaved as stated: {'yes' if ok_all else 'NO'}.  Report: reports/judge_proof_demo.md")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
