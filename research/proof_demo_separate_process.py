"""Proof-carrying commerce, demonstrated with a buyer that is a completely separate process.

    python research/proof_demo_separate_process.py          -> reports/proof_demo_separate_process.md

The seller runs here and writes signed offers and a receipt to a scratch folder. The buyer is `python verifier/buyer_cli.py`, started
as a new operating-system process that can read only the files handed to it: the published catalogue (costs removed), the published
policy, the store's key registry and the document to check. Each step prints what the buyer process answered."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("verifier", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import copy, json, secrets, subprocess, sys, tempfile
from pathlib import Path
import harness as H
import trust

STORE, POLICY = H.load_store(), H.load_policy()
steps = []


def issue(env_key=None, negotiation="neg-demo"):
    """Run a short negotiation with the seller (optionally under another signing key) and return (offers, receipt, final deal lines)."""
    if env_key:
        _os.environ["STORE_SIGNING_KEY"] = env_key
    else:
        _os.environ.pop("STORE_SIGNING_KEY", None)
    import importlib, my_seller
    importlib.reload(my_seller)
    s = my_seller.Seller(STORE, POLICY)
    s.start(negotiation)
    offers, receipt, deal = [], None, None
    sku = "S100"
    price = int(STORE[sku]["price"] * 0.62)
    for rnd in range(1, 11):
        out = s.respond({"type": "request" if rnd == 1 else "counter", "round": rnd, "text": "hello",
                         "items": [{"sku": sku, "qty": 1, "unit_price": price}]})
        if out.get("type") == "offer":
            offers.append(out)
            price = min(int(out["items"][0]["unit_price"]), price + int(STORE[sku]["price"] * 0.06))
        elif out.get("type") == "accept":
            receipt = out.get("receipt") or (out.get("proof") or {}).get("receipt")
            deal = [{"sku": sku, "qty": 1, "unit_price": price}]
            offers.append(out)
            break
    _os.environ.pop("STORE_SIGNING_KEY", None)
    return offers, receipt, deal


def seed_to_public(seed_hex):
    import my_seller
    return my_seller.ed25519_public_key(bytes.fromhex(seed_hex)).hex()


def main():
    work = Path(tempfile.mkdtemp(prefix="buyer-proc-"))
    public_catalogue = [{k: v for k, v in r.items() if k != "cost"} for r in STORE.values()]
    (work / "catalogue.json").write_text(json.dumps(public_catalogue), encoding="utf-8")
    (work / "policy.json").write_text(json.dumps(POLICY), encoding="utf-8")
    registry = trust.KeyRegistry.load(_ROOT / "verifier" / "key_registry.json")
    reg_path = work / "key_registry.json"
    registry.dump(reg_path)

    def buyer(mode, doc, *extra, name):
        f = work / f"{name}.json"
        f.write_text(json.dumps(doc), encoding="utf-8")
        cmd = [sys.executable, str(_ROOT / "verifier" / "buyer_cli.py"), mode, str(f), "--registry", str(reg_path),
               "--catalogue", str(work / "catalogue.json"), "--policy", str(work / "policy.json"), *extra]
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(work))
        res = json.loads(r.stdout or "{}")
        return r.returncode, res

    def step(title, code, res, expect_ok):
        ok = (code == 0) == expect_ok
        reasons = "; ".join(f"{x['check']}: {x['reason']}" for x in res.get("reasons", [])) or "none"
        steps.append((title, "accepted" if code == 0 else "rejected", reasons, ok))
        print(f"{'OK ' if ok else 'BAD'} {title}: buyer process {'accepted' if code == 0 else 'rejected'} ({reasons[:110]})")

    offers, receipt, deal = issue(negotiation="neg-A")
    first = next(o for o in offers if o.get("type") == "offer")
    cv = first["proof"]["catalogue_version"]
    seen = work / "seen.json"
    step("1 genuine offer, separate buyer process", *buyer("offer", first, "--negotiation", "neg-A", "--sequence", str(first["proof"]["seq"]), "--catalogue-version", cv, "--seen", str(seen), name="o1"), True)
    step("2 same offer submitted again (replay)", *buyer("offer", first, "--negotiation", "neg-A", "--sequence", str(first["proof"]["seq"]), "--catalogue-version", cv, "--seen", str(seen), name="o1b"), False)
    tampered = copy.deepcopy(first)
    tampered["items"][0]["unit_price"] -= 100
    step("3 price changed in transit", *buyer("offer", tampered, "--negotiation", "neg-A", name="o2"), False)
    step("4 offer from negotiation A replayed into session B", *buyer("offer", first, "--negotiation", "neg-B", name="o3"), False)
    step("5 offer signed against an out-of-date catalogue / stock", *buyer("offer", first, "--catalogue-version", "0" * 16, name="o4"), False)

    new_seed = secrets.token_hex(32)
    new_pub = seed_to_public(new_seed)
    old_id = first["proof"]["key_id"]
    registry.rotate(old_id, new_pub, "scheduled rotation")
    registry.dump(reg_path)
    offers_b, receipt_b, deal_b = issue(new_seed, "neg-C")
    first_b = next(o for o in offers_b if o.get("type") == "offer")
    step("6 key rotation: offer under the NEW key", *buyer("offer", first_b, "--negotiation", "neg-C", name="o5"), True)
    step("7 key rotation: fresh offer under the RETIRED key", *buyer("offer", first, "--negotiation", "neg-A", name="o6"), False)
    if receipt is not None:
        step("8 after the sale: receipt signed by the now-retired key still verifies", *buyer("receipt", receipt, "--accepted", str(_write(work, "deal.json", deal)), name="r1"), True)
        bad_deal = [{"sku": deal[0]["sku"], "qty": 1, "unit_price": deal[0]["unit_price"] + 50}]
        step("9 after the sale: receipt does not match what the buyer accepted", *buyer("receipt", receipt, "--accepted", str(_write(work, "bad.json", bad_deal)), name="r2"), False)
        forged = copy.deepcopy(receipt)
        forged["total"] = forged["total"] - 100
        step("10 after the sale: receipt altered", *buyer("receipt", forged, name="r3"), False)
    registry.revoke(new_pub and trust.key_id_of(bytes.fromhex(new_pub)), "signing key reported stolen")
    registry.dump(reg_path)
    step("11 revocation: offer signed by a revoked key", *buyer("offer", first_b, "--negotiation", "neg-C", name="o7"), False)
    if receipt_b is not None:
        step("12 revocation: receipt signed by a revoked key", *buyer("receipt", receipt_b, name="r4"), False)

    good = all(s[3] for s in steps)
    md = ["# Proof-carrying commerce: separate buyer process", "",
          "Seller and buyer are different operating-system processes. The buyer (`verifier/buyer_cli.py`) is given only the published "
          "catalogue with costs removed, the published policy, the store's key registry and the document to check. It never sees a "
          "cost, a minimum price or a private key.", "", "| step | buyer process said | reasons | as expected |", "|---|---|---|---|"]
    md += [f"| {t} | {a} | {r.replace('|', '/')} | {'yes' if ok else 'NO'} |" for t, a, r, ok in steps]
    md += ["", f"All steps behaved as expected: {'yes' if good else 'NO'}.", "",
           "Keys here are throwaway test keys generated for the demonstration. Rotation and revocation are entries in the "
           "store's published key registry (`verifier/key_registry.json`); managed key storage and an automatic publishing channel "
           "are not built (`docs/implemented_vs_proposed.md`)."]
    (_ROOT / "reports" / "proof_demo_separate_process.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return 0 if good else 1


def _write(work, name, obj):
    p = work / name
    p.write_text(json.dumps(obj), encoding="utf-8")
    return p


if __name__ == "__main__":
    sys.exit(main())
