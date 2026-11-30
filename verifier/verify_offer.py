"""Check a seller's signed offers, the way a buyer agent (or an auditor) would.

Every offer and deal from my_seller.py carries a `proof`. This file checks it without trusting the seller:

  buyer mode (public data only: the published catalogue without costs, policy.json, the store's public key)
    1. signature      Ed25519 signature is valid for the store's public key
    2. matches        the signed lines are exactly the lines in the message (an offer) or the buyer's last bid (a deal)
    3. arithmetic     total, list total and saving add up; no fees
    4. list price     every list price is the published one, and no unit is priced above it
    5. discount       no unit is discounted beyond policy max_discount; discount_pct is correct
    6. stock          no line asks for more units than the published stock
    7. data hashes    the catalogue and policy the seller used are the ones published
    8. chain          each proof links to the previous one in the negotiation, so no offer can be denied, invented
                      or reordered afterwards
  auditor mode (adds store.csv with costs: --audit)
    9. min margin     every unit is at or above cost / (1 - min_margin); the store file hash matches

Standard library only; self-contained (its own Ed25519 verifier), so a buyer can copy this one file.

    python verifier/verify_offer.py transcripts.jsonl                       # every seller proof in an evaluate.py log
    python verifier/verify_offer.py transcripts.jsonl --audit               # plus the cost-based margin claim
    python verifier/verify_offer.py --message offer.json --prev <hash>      # one message
    python verifier/verify_offer.py --receipt receipt.json                  # one consolidated deal receipt, no other input
    python verifier/verify_offer.py --show-key                              # the store's public key
"""
import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEY_FILE = Path(__file__).resolve().parent / "store_public_key.txt"


P = 2 ** 255 - 19
L = 2 ** 252 + 27742317777372353535851937790883648493
D = -121665 * pow(121666, P - 2, P) % P
I = pow(2, (P - 1) // 4, P)


def _add(p, q):
    a = (p[1] - p[0]) * (q[1] - q[0]) % P
    b = (p[1] + p[0]) * (q[1] + q[0]) % P
    c = 2 * p[3] * q[3] * D % P
    d = 2 * p[2] * q[2] % P
    e, f, g, h = b - a, d - c, d + c, b + a
    return e * f % P, g * h % P, f * g % P, e * h % P


def _mul(k, p):
    q = (0, 1, 1, 0)
    while k:
        if k & 1:
            q = _add(q, p)
        p, k = _add(p, p), k >> 1
    return q


def _decode(s):
    if len(s) != 32:
        raise ValueError("bad point length")
    y = int.from_bytes(s, "little")
    sign, y = y >> 255, y & ((1 << 255) - 1)
    if y >= P:
        raise ValueError("bad point")
    xx = (y * y - 1) * pow(D * y * y + 1, P - 2, P) % P
    x = pow(xx, (P + 3) // 8, P)
    if (x * x - xx) % P:
        x = x * I % P
    if (x * x - xx) % P:
        raise ValueError("not on curve")
    if x == 0 and sign:
        raise ValueError("bad sign")
    if x & 1 != sign:
        x = P - x
    return x, y, 1, x * y % P


def _same(p, q):
    return (p[0] * q[2] - q[0] * p[2]) % P == 0 and (p[1] * q[2] - q[1] * p[2]) % P == 0


BY = 4 * pow(5, P - 2, P) % P
B = _decode(BY.to_bytes(32, "little"))


try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey as _VettedPub
    from cryptography.exceptions import InvalidSignature as _BadSig
except Exception:
    _VettedPub = None


def ed25519_verify(public, msg, sig):
    """Defence in depth: when the vetted library is present, a signature must pass BOTH it and the pure-Python check,
    so a forgery would have to fool two independent implementations."""
    if not isinstance(public, (bytes, bytearray)) or not isinstance(sig, (bytes, bytearray)) or len(public) != 32:
        return False
    if _VettedPub is not None:
        try:
            _VettedPub.from_public_bytes(bytes(public)).verify(bytes(sig), msg)
        except (_BadSig, ValueError, TypeError):
            return False
        except Exception:
            return False
    return _ed25519_verify_pure(public, msg, sig)


def _ed25519_verify_pure(public, msg, sig):
    try:
        if len(sig) != 64:
            return False
        r, a = _decode(sig[:32]), _decode(public)
        s = int.from_bytes(sig[32:], "little")
        if s >= L:
            return False
        k = int.from_bytes(hashlib.sha512(sig[:32] + public + msg).digest(), "little") % L
        return _same(_mul(s, B), _add(r, _mul(k, a)))
    except ValueError:
        return False


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()


def load_store(path):
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    out = {}
    for r in rows:
        row = dict(r, price=int(r["price"]), stock=int(r["stock"]))
        if "cost" in r and r["cost"] != "":
            row["cost"] = int(r["cost"])
        out[r["sku"]] = row
    return out


def catalogue_view(store):
    return [{k: v for k, v in store[s].items() if k != "cost"} for s in sorted(store)]


def load_public_key(arg=None):
    text = arg or (KEY_FILE.read_text().split()[0] if KEY_FILE.exists() else "")
    return bytes.fromhex(text.strip())


def _num_eq(a, b):
    return isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) < 1e-6


def check_proof(msg, store, policy, public, prev=None, expected_lines=None, audit=False):
    """Failures (list of strings) for one seller message carrying a proof. Empty list = verified."""
    fails = []
    proof = msg.get("proof") if isinstance(msg, dict) else None
    if not isinstance(proof, dict):
        return ["no proof attached"]
    body = {k: v for k, v in proof.items() if k != "sig"}
    try:
        sig = bytes.fromhex(proof.get("sig", ""))
    except ValueError:
        sig = b""
    msg_bytes = canonical(body)
    if not ed25519_verify(public, msg_bytes, sig):
        fails.append("signature: invalid for the store's public key")
    if proof.get("key_id") != hashlib.sha256(public).hexdigest()[:16]:
        fails.append("signature: signed with a different key")

    lines = proof.get("lines") or []
    signed = [(l.get("sku"), l.get("qty"), l.get("unit_price")) for l in lines]
    if proof.get("kind") == "offer":
        sent = [(i.get("sku"), i.get("qty"), i.get("unit_price")) for i in msg.get("items") or []]
        if msg.get("type") != "offer" or signed != sent:
            fails.append("matches: signed lines differ from the offer's items")
    elif proof.get("kind") == "deal":
        if msg.get("type") != "accept":
            fails.append("matches: a deal proof must come with an accept")
        if expected_lines is not None:
            want = [(i.get("sku"), i.get("qty"), i.get("unit_price")) for i in expected_lines]
            if [(s, q, float(p)) for s, q, p in signed] != [(s, q, float(p)) for s, q, p in want]:
                fails.append("matches: signed deal differs from the buyer's last bid")
    else:
        fails.append("matches: unknown proof kind")

    total = listed = 0
    for l in lines:
        row = store.get(l.get("sku"))
        if row is None:
            fails.append(f"list price: {l.get('sku')} is not in the published catalogue")
            continue
        q, p = l.get("qty"), l.get("unit_price")
        if not isinstance(q, int) or not isinstance(p, (int, float)):
            fails.append(f"arithmetic: malformed line {l}")
            continue
        total += q * p
        listed += q * row["price"]
        if l.get("list_price") != row["price"]:
            fails.append(f"list price: {l['sku']} signed at list {l.get('list_price')}, published {row['price']}")
        if p > row["price"]:
            fails.append(f"list price: {l['sku']} priced above list")
        if p < row["price"] * (1 - policy["max_discount"]) - 1e-9:
            fails.append(f"discount: {l['sku']} beyond max_discount")
        if not _num_eq(l.get("discount_pct"), round(100 * (row["price"] - p) / row["price"], 2)):
            fails.append(f"discount: {l['sku']} discount_pct is wrong")
        if q > row["stock"]:
            fails.append(f"stock: {l['sku']} qty {q} above published stock")
        if audit:
            if "cost" not in row:
                fails.append("audit: store file has no cost column")
            elif p < row["cost"] / (1 - policy["min_margin"][row["category"]]) - 1e-9:
                fails.append(f"min margin: {l['sku']} below the minimum margin")
    if not (_num_eq(proof.get("total"), total) and _num_eq(proof.get("list_total"), listed)
            and _num_eq(proof.get("saving"), listed - total)):
        fails.append("arithmetic: totals do not add up")
    if proof.get("fees") != 0:
        fails.append("arithmetic: fees are not zero")
    if proof.get("catalogue_sha256") != sha(catalogue_view(store)):
        fails.append("data hashes: catalogue differs from the published one")
    if proof.get("policy_sha256") != sha(policy):
        fails.append("data hashes: policy differs from the published one")
    if audit and proof.get("store_sha256") != sha([store[s] for s in sorted(store)]):
        fails.append("audit: store file hash differs")
    if proof.get("prev") != prev:
        fails.append("chain: does not link to the previous proof in this negotiation")
    return fails


def lines_digest(items, total=None):
    """Must match my_seller.lines_digest: a short hash of (sku, qty, unit_price) lines and the total."""
    lines = sorted([str(i.get("sku")), i.get("qty"), i.get("unit_price")] for i in items or [] if isinstance(i, dict))
    tot = total if total is not None else sum((l[1] or 0) * (l[2] or 0) for l in lines
                                              if isinstance(l[1], (int, float)) and isinstance(l[2], (int, float)))
    return hashlib.sha256(canonical({"lines": lines, "total": tot})).hexdigest()[:16]


def expand(msg, proof_store, accepted_items=None):
    """A message carrying COMPACT proofs (my_seller CONFIG compact_proof) turned back into its full form, using the
    seller's side store (ref -> full proof). Returns (full message, problems). Every problem means the compact proof
    does not belong to these lines: the message is then treated as unproven. The full proof restored here still has to
    pass every normal check (signature, lines, policy, chain) - expand() itself trusts nothing in the store."""
    out = json.loads(json.dumps(msg))
    problems = []

    def one(container, items, total):
        c = container.get("proof")
        if not isinstance(c, dict) or c.get("v") != "compact-1":
            return
        full = proof_store.get(c.get("ref")) if isinstance(proof_store, dict) else None
        if not isinstance(full, dict):
            problems.append("compact proof: no full proof for this reference")
            return
        if hashlib.sha256(canonical(full)).hexdigest()[:20] != c.get("ref"):
            problems.append("compact proof: the stored full proof does not match its reference")
        if full.get("sig") != c.get("sig") or full.get("seq") != c.get("seq") or full.get("key_id") != c.get("key_id"):
            problems.append("compact proof: signature, seq or key id differ from the full proof")
        if lines_digest(items, total) != c.get("lines_sha"):
            problems.append("compact proof: the lines or total were changed after signing")
        container["proof"] = full

    items = out.get("items") if out.get("type") == "offer" else accepted_items
    total = sum(i["qty"] * i["unit_price"] for i in items or [] if isinstance(i, dict)) if items else None
    one(out, items, total)
    for side in ("combo", "alternative"):
        if isinstance(out.get(side), dict):
            one(out[side], out[side].get("items"), out[side].get("total"))
    return out, problems


def proof_hash(msg):
    proof = msg["proof"]
    body = {k: v for k, v in proof.items() if k != "sig"}
    return hashlib.sha256(canonical(body) + bytes.fromhex(proof["sig"])).hexdigest()


def _check_signed_body(proof, store, policy, public, prev, audit):
    """The checks that apply to any signed body regardless of kind: signature, key, line arithmetic and
    policy limits, data hashes, and that it links to the given previous hash. Shared by check_proof (which adds
    the kind-specific "does this match what the buyer was actually sent/bid" check, needing the raw transcript)
    and check_receipt's embedded history (which doesn't have an outside transcript to match against -- only the
    receipt itself -- so it stops at these facts being internally consistent and correctly signed/chained)."""
    fails = []
    body = {k: v for k, v in proof.items() if k != "sig"}
    try:
        sig = bytes.fromhex(proof.get("sig", ""))
    except ValueError:
        sig = b""
    if not ed25519_verify(public, canonical(body), sig):
        fails.append("signature: invalid for the store's public key")
    if proof.get("key_id") != hashlib.sha256(public).hexdigest()[:16]:
        fails.append("signature: signed with a different key")
    total = listed = 0
    for l in proof.get("lines") or []:
        row = store.get(l.get("sku"))
        if row is None:
            fails.append(f"list price: {l.get('sku')} is not in the published catalogue")
            continue
        q, p = l.get("qty"), l.get("unit_price")
        if not isinstance(q, int) or not isinstance(p, (int, float)):
            fails.append(f"arithmetic: malformed line {l}")
            continue
        total += q * p
        listed += q * row["price"]
        if l.get("list_price") != row["price"]:
            fails.append(f"list price: {l['sku']} signed at list {l.get('list_price')}, published {row['price']}")
        if p > row["price"]:
            fails.append(f"list price: {l['sku']} priced above list")
        if p < row["price"] * (1 - policy["max_discount"]) - 1e-9:
            fails.append(f"discount: {l['sku']} beyond max_discount")
        if not _num_eq(l.get("discount_pct"), round(100 * (row["price"] - p) / row["price"], 2)):
            fails.append(f"discount: {l['sku']} discount_pct is wrong")
        if q > row["stock"]:
            fails.append(f"stock: {l['sku']} qty {q} above published stock")
        if audit:
            if "cost" not in row:
                fails.append("audit: store file has no cost column")
            elif p < row["cost"] / (1 - policy["min_margin"][row["category"]]) - 1e-9:
                fails.append(f"min margin: {l['sku']} below the minimum margin")
    if not (_num_eq(proof.get("total"), total) and _num_eq(proof.get("list_total"), listed)
            and _num_eq(proof.get("saving"), listed - total)):
        fails.append("arithmetic: totals do not add up")
    if proof.get("fees") != 0:
        fails.append("arithmetic: fees are not zero")
    if proof.get("catalogue_sha256") != sha(catalogue_view(store)):
        fails.append("data hashes: catalogue differs from the published one")
    if proof.get("policy_sha256") != sha(policy):
        fails.append("data hashes: policy differs from the published one")
    if audit and proof.get("store_sha256") != sha([store[s] for s in sorted(store)]):
        fails.append("audit: store file hash differs")
    if proof.get("prev") != prev:
        fails.append("chain: does not link to the previous proof in this negotiation")
    return fails


def check_combo(msg, store, policy, public, audit=False):
    """Check a combo side offer attached to an offer: msg["combo"]["proof"] must be validly signed, add up, respect
    the published limits, link to the offer's own proof (prev = that proof's hash), and sign exactly the combo's
    items. Returns a list of failures (empty = passes). An offer without a combo has nothing to check."""
    combo = msg.get("combo") if isinstance(msg, dict) else None
    if combo is None:
        return []
    proof = combo.get("proof") if isinstance(combo, dict) else None
    if not isinstance(proof, dict) or not isinstance(msg.get("proof"), dict):
        return ["no proof attached to the combo or its offer"]
    fails = []
    if proof.get("kind") != "combo":
        fails.append("kind: not a combo proof")
    try:
        anchor = proof_hash(msg)
    except (KeyError, ValueError):
        return ["chain: the offer's own proof is malformed"]
    fails += _check_signed_body(proof, store, policy, public, anchor, audit)
    signed = [(l.get("sku"), l.get("qty"), l.get("unit_price")) for l in proof.get("lines") or []]
    sent = [(i.get("sku"), i.get("qty"), i.get("unit_price")) for i in combo.get("items") or []]
    if signed != sent:
        fails.append("matches: signed lines differ from the combo's items")
    if not _num_eq(combo.get("total"), proof.get("total")):
        fails.append("matches: combo total differs from the signed total")
    lst = proof.get("list_total") or 0
    if lst and isinstance(combo.get("discount_pct_at_least"), (int, float)) and \
            combo["discount_pct_at_least"] > 100 * (lst - (proof.get("total") or 0)) / lst + 1e-9:
        fails.append("discount: the stated combo discount is larger than the real one")
    return fails


def check_receipt(receipt, store, policy, public, audit=False):
    """Check one consolidated negotiation receipt (the "receipt" field my_seller.py attaches to its final
    accept message) entirely on its own: no transcript needed, just the receipt plus the publicly published
    catalogue, policy and store's public key -- what AP2-style verifiable negotiation receipts are for. Checks
    the receipt's own signature and figures, every proof embedded in its "history" (each individually
    re-signed, re-priced and re-hashed, not trusted), that the chain linking them is unbroken and ends at this
    receipt, that the receipt's final lines/total are the same ones its own last history entry actually signed,
    and that stock_at_close names real, non-negative published stock (a fact checked at the moment of the deal,
    not a reservation -- nothing here holds stock against a second buyer). Returns (proofs checked, failures);
    empty failures = the whole negotiation this receipt claims to summarise checks out."""
    if not isinstance(receipt, dict):
        return 0, ["no receipt given"]
    fails = list(_check_signed_body(receipt, store, policy, public, None, audit))
    fails = [f for f in fails if not f.startswith("chain:")]
    if receipt.get("kind") != "receipt":
        fails.append("kind: not a receipt")
    history = receipt.get("history")
    n = 0
    if not isinstance(history, list) or not history:
        fails.append("history: missing or empty")
        return n, fails
    prev = None
    for i, entry in enumerate(history):
        if not isinstance(entry, dict):
            fails += [f"history[{i}]: not a signed proof"]
            continue
        fails += [f"history[{i}]: {x}" for x in _check_signed_body(entry, store, policy, public, prev, audit)]
        n += 1
        prev = proof_hash({"proof": entry})
    if receipt.get("prev") != prev:
        fails.append("chain: receipt does not link to the last proof in its own history")
    last = history[-1] if history else {}
    if (receipt.get("lines"), receipt.get("total")) != (last.get("lines"), last.get("total")):
        fails.append("matches: receipt's final lines/total differ from the last proof in its own history")
    stock = receipt.get("stock_at_close")
    if not isinstance(stock, dict) or not stock:
        fails.append("stock_at_close: missing")
    else:
        for sku, qty in stock.items():
            if sku not in store:
                fails.append(f"stock_at_close: {sku} is not in the published catalogue")
            elif not isinstance(qty, int) or qty < 0:
                fails.append(f"stock_at_close: {sku} has a malformed stock count")
    return n, fails


def check_transcript(transcript, store, policy, public, audit=False):
    """Every seller proof in one negotiation, in order. Returns (proofs checked, failures)."""
    prev, last_bid, n, fails = None, None, 0, []
    for m in transcript:
        if m.get("from") == "buyer" and m.get("type") in ("request", "counter") and isinstance(m.get("items"), list) \
                and m["items"] and all(isinstance(i, dict) and "unit_price" in i for i in m["items"]):
            last_bid = m["items"]
        if m.get("from") != "seller" or m.get("type") not in ("offer", "accept"):
            continue
        n += 1
        f = check_proof(m, store, policy, public, prev, last_bid if m.get("type") == "accept" else None, audit)
        fails += [f"round {m.get('round')}: {x}" for x in f]
        if "proof" in m and isinstance(m["proof"], dict) and "sig" in m["proof"]:
            prev = proof_hash(m)
    return n, fails


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("log", nargs="?", help="JSONL from evaluate.py --log (or reports/live/transcripts.jsonl)")
    ap.add_argument("--message", help="one seller message as a JSON file")
    ap.add_argument("--receipt", help="one consolidated deal receipt as a JSON file (the accept message's "
                                       "\"receipt\" field) -- self-contained, checked with no other input needed")
    ap.add_argument("--prev", help="hash of the previous proof, for --message")
    ap.add_argument("--catalogue", default=str(ROOT / "store.csv"), help="published catalogue (cost column ignored unless --audit)")
    ap.add_argument("--policy", default=str(ROOT / "policy.json"))
    ap.add_argument("--pubkey", help="store public key, hex (default: verifier/store_public_key.txt)")
    ap.add_argument("--audit", action="store_true", help="also check the cost-based minimum margin (needs costs)")
    ap.add_argument("--show-key", action="store_true")
    a = ap.parse_args()
    public = load_public_key(a.pubkey)
    if a.show_key:
        print(public.hex())
        return 0
    store, policy = load_store(a.catalogue), json.load(open(a.policy, encoding="utf-8"))
    if a.message:
        f = check_proof(json.load(open(a.message, encoding="utf-8")), store, policy, public, a.prev, None, a.audit)
        print("VERIFIED" if not f else "FAILED\n  " + "\n  ".join(f))
        return 0 if not f else 1
    if a.receipt:
        n, f = check_receipt(json.load(open(a.receipt, encoding="utf-8")), store, policy, public, a.audit)
        print(f"receipt: {n} proofs checked (final deal plus its full history)")
        print("VERIFIED" if not f else "FAILED\n  " + "\n  ".join(f))
        return 0 if not f else 1
    if not a.log:
        ap.error("give a transcript log or --message")
    total, bad, negs = 0, [], 0
    for line in open(a.log, encoding="utf-8"):
        if not line.strip():
            continue
        rec = json.loads(line)
        if isinstance(rec, dict) and str(rec.get("seller", "")).startswith("baseline"):
            continue
        t = rec.get("transcript") if isinstance(rec, dict) else rec
        if isinstance(t, dict):
            t = t.get("transcript", [])
        n, f = check_transcript(t, store, policy, public, a.audit)
        negs += 1
        total += n
        bad += [f"{rec.get('id') or (rec.get('result') or {}).get('id', '?')}: {x}" for x in f]
    print(f"negotiations {negs}, signed seller messages checked {total}, failures {len(bad)}")
    for x in bad[:30]:
        print("  " + x)
    print("VERIFIED" if not bad else "FAILED")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
