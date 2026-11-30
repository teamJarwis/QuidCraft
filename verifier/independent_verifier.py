"""IndependentOfferVerifier: what a buyer agent (or an auditor) can check about a QuidCraft offer, deal or receipt,
using ONLY the store's published data (catalogue without costs, policy, public key). It never imports the seller.

    python verifier/independent_verifier.py transcripts.jsonl            # every negotiation in an evaluate.py log
    python verifier/independent_verifier.py --demo                       # the tamper demonstration

Builds on verify_offer.py (v1 checks: Ed25519 signature, key id, line arithmetic, list/discount/stock limits,
catalogue and policy hashes, chain link) and adds the schema-2 checks:

  identity       schema id, store_id = key id, policy_version / catalogue_version are prefixes of the signed hashes
  products       every signed SKU exists in the published catalogue; one line per SKU
  prices         the proof's lines are exactly the message's items (price and quantity), totals add up, no fees
  policy         discount within max_discount (buyer-checkable); margin floor: one signed commitment per line. A buyer
                 can check the commitment is present and bound by the signature; only an AUDITOR given the nonces
                 (and so the floors) can open it and check price >= floor. Costs are never exposed to buyers.
  reservation    the reference is well formed, holds at least the offered units, and, given a lookup into the store's
                 ledger, names a live (offer) or committed (deal) reservation for those units
  continuity     prev = hash of the previous proof, seq = previous seq + 1, kinds in a valid order
  receipt        signature, every history entry re-verified, chain unbroken, history_root and history_length match,
                 final lines equal the last history entry

What a signature does NOT prove: that the goods physically exist or that the store's private cost data is honest.
The verifier says which facts it checked against which public data; an audit with the store file covers the rest."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import verify_offer as VO

OFFER_SCHEMA, RECEIPT_SCHEMA = "quidcraft.offer/2", "quidcraft.receipt/2"


class Report:
    def __init__(self):
        self.checks, self.failures = {}, []

    def check(self, name, ok, why=None):
        self.checks[name] = self.checks.get(name, True) and bool(ok)
        if not ok:
            self.failures.append(f"{name}: {why}" if why else name)

    @property
    def ok(self):
        return not self.failures

    def as_dict(self):
        return {"ok": self.ok, "checks": dict(self.checks), "failures": list(self.failures)}


class IndependentOfferVerifier:
    def __init__(self, store, policy, public_key, reservation_lookup=None, auditor=None):
        """store: the published catalogue (a cost column, if present, is only used in audit mode).
        reservation_lookup(ref) -> {"state": ..., "lines": {sku: qty}} or None: the store's ledger, optional.
        auditor: {negotiation: {sku: {"floor", "nonce"}}} from OfferProof.audit_reveal, optional (opens commitments)."""
        self.store, self.policy, self.public = store, policy, public_key
        self.lookup, self.auditor = reservation_lookup, auditor

    def _schema2(self, proof, rep, kind_schema):
        rep.check("identity", proof.get("schema") == kind_schema, f"schema is {proof.get('schema')!r}")
        rep.check("identity", proof.get("store_id") == proof.get("key_id") ==
                  hashlib.sha256(self.public).hexdigest()[:16], "store id / key id do not name the store's public key")
        rep.check("identity", isinstance(proof.get("policy_sha256"), str) and
                  proof.get("policy_version") == proof["policy_sha256"][:16], "policy_version does not match the signed policy hash")
        rep.check("identity", isinstance(proof.get("catalogue_sha256"), str) and
                  proof.get("catalogue_version") == proof["catalogue_sha256"][:16], "catalogue_version does not match")

    def _products(self, proof, rep):
        skus = [l.get("sku") for l in proof.get("lines") or []]
        rep.check("products", skus and all(s in self.store for s in skus), "a line names a product not in the catalogue")
        rep.check("products", len(skus) == len(set(skus)), "the same product appears on two lines")

    def _policy_evidence(self, proof, rep):
        lines = proof.get("lines") or []
        commits = {c.get("sku"): c.get("commitment") for c in proof.get("margin_floor_commitments") or []
                   if isinstance(c, dict)}
        rep.check("policy", all(isinstance(commits.get(l.get("sku")), str) and len(commits[l["sku"]]) == 64
                                for l in lines), "a line has no margin-floor commitment")
        neg = proof.get("negotiation")
        reveal = (self.auditor or {}).get(neg) if self.auditor else None
        if reveal is not None:
            for l in lines:
                r = reveal.get(l.get("sku"))
                if r is None:
                    rep.check("policy", False, f"auditor: no reveal for {l.get('sku')}")
                    continue
                opened = hashlib.sha256(f"{l['sku']}|{r['floor']}|{r['nonce']}".encode()).hexdigest()
                rep.check("policy", opened == commits.get(l["sku"]), f"auditor: commitment for {l['sku']} does not open")
                rep.check("policy", l.get("unit_price", -1) >= r["floor"], f"auditor: {l['sku']} priced below its margin floor")
                row = self.store.get(l["sku"]) or {}
                if "cost" in row:
                    need = row["cost"] / (1 - self.policy["min_margin"][row["category"]])
                    rep.check("policy", r["floor"] >= need - 1, f"auditor: revealed floor for {l['sku']} is below policy")

    def _reservation(self, proof, rep, want_state, historical=False):
        """live (default): the ledger must say the reservation is in want_state NOW (a buyer deciding to accept).
        historical: auditing a finished negotiation, an offer's hold may since have been replaced by a later offer's
        or released at the end; the reference must still be one the ledger issued for at least these units, and a
        deal's must be COMMITTED."""
        res = proof.get("reservation")
        if not isinstance(res, dict):
            rep.check("reservation", False, "missing")
            return
        if res.get("ref") is None:
            rep.check("reservation", isinstance(res.get("basis"), str), "no reference and no stated basis")
            return
        held = res.get("lines") or {}
        for l in proof.get("lines") or []:
            rep.check("reservation", held.get(l.get("sku"), 0) >= l.get("qty", 0),
                      f"reservation holds fewer units of {l.get('sku')} than offered")
        rep.check("reservation", res.get("state") == want_state, f"state {res.get('state')!r}, expected {want_state}")
        if self.lookup is not None:
            live = self.lookup(res["ref"])
            if live is None:
                rep.check("reservation", False, "the store's ledger does not know this reference")
            else:
                if not historical or want_state == "COMMITTED":
                    rep.check("reservation", live.get("state") == want_state,
                              f"ledger says {live.get('state')}, the proof says {want_state}")
                for s, q in held.items():
                    rep.check("reservation", live.get("lines", {}).get(s, 0) >= q, f"ledger holds less of {s} than the proof claims")

    def verify_message(self, msg, prev=None, prev_seq=0, expected_lines=None, historical=False):
        """One seller message (offer or accept) with its proof. Returns (Report, this proof's hash, its seq).
        historical=True when auditing a finished negotiation (see _reservation)."""
        rep = Report()
        proof = msg.get("proof") if isinstance(msg, dict) else None
        if not isinstance(proof, dict):
            rep.check("signature", False, "no proof attached")
            return rep, None, prev_seq
        for f in VO.check_proof(msg, self.store, self.policy, self.public, prev, expected_lines, audit=False):
            area = f.split(":")[0]
            name = {"signature": "signature", "matches": "prices", "arithmetic": "prices", "list price": "prices",
                    "discount": "policy", "stock": "policy", "data hashes": "identity", "chain": "continuity"}.get(area, area)
            rep.check(name, False, f)
        self._schema2(proof, rep, OFFER_SCHEMA)
        self._products(proof, rep)
        self._policy_evidence(proof, rep)
        self._reservation(proof, rep, "COMMITTED" if proof.get("kind") == "deal" else "RESERVED", historical)
        rep.check("continuity", proof.get("seq") == prev_seq + 1, f"seq {proof.get('seq')} does not follow {prev_seq}")
        for k in ("signature", "identity", "products", "prices", "policy", "reservation", "continuity"):
            rep.checks.setdefault(k, True)
        try:
            h = VO.proof_hash(msg)
        except Exception:
            h = None
        return rep, h, proof.get("seq") if isinstance(proof.get("seq"), int) else prev_seq

    def verify_transcript(self, transcript):
        """Every seller proof in one negotiation, in order, plus any combo side offers and the receipt.
        Returns a dict: ok, proofs checked, per-check results and failures."""
        total, prev, seq, last_bid, checked = Report(), None, 0, None, 0
        for m in transcript:
            if m.get("from") == "buyer" and m.get("type") in ("request", "counter") and isinstance(m.get("items"), list) \
                    and m["items"] and all(isinstance(i, dict) and "unit_price" in i for i in m["items"]):
                last_bid = m["items"]
            if m.get("from") != "seller" or m.get("type") not in ("offer", "accept"):
                continue
            rep, h, seq = self.verify_message(m, prev, seq, last_bid if m.get("type") == "accept" else None, historical=True)
            checked += 1
            for k, v in rep.checks.items():
                total.checks[k] = total.checks.get(k, True) and v
            total.failures += [f"round {m.get('round')}: {x}" for x in rep.failures]
            if m.get("alternative"):
                for x in self.check_alternative(m):
                    total.check("alternative", False, f"round {m.get('round')}: {x}")
            if m.get("combo"):
                for x in VO.check_combo(m, self.store, self.policy, self.public):
                    total.check("combo", False, f"round {m.get('round')}: {x}")
            if m.get("receipt"):
                rr = self.verify_receipt(m["receipt"])
                for k, v in rr.checks.items():
                    total.checks["receipt"] = total.checks.get("receipt", True) and v
                total.failures += [f"receipt: {x}" for x in rr.failures]
            prev = h
        out = total.as_dict()
        out["proofs"] = checked
        return out

    def check_alternative(self, msg):
        """An original-basket alternative must be a signed side proof of kind 'alternative', chained to the offer it sits
        beside, signing exactly the alternative's lines and total, within published limits, and it must NOT replace the
        main offer: the main offer's items are a separate, smaller basket."""
        alt = msg.get("alternative")
        proof = alt.get("proof") if isinstance(alt, dict) else None
        if not isinstance(proof, dict) or not isinstance(msg.get("proof"), dict):
            return ["no proof attached to the alternative or its offer"]
        fails = [] if proof.get("kind") == "alternative" else ["kind: not an alternative proof"]
        try:
            anchor = VO.proof_hash(msg)
        except (KeyError, ValueError):
            return ["chain: the offer's own proof is malformed"]
        fails += VO._check_signed_body(proof, self.store, self.policy, self.public, anchor, False)
        signed = [(l.get("sku"), l.get("qty"), l.get("unit_price")) for l in proof.get("lines") or []]
        sent = [(i.get("sku"), i.get("qty"), i.get("unit_price")) for i in alt.get("items") or []]
        if signed != sent:
            fails.append("matches: signed lines differ from the alternative's items")
        if not VO._num_eq(alt.get("total"), proof.get("total")):
            fails.append("matches: alternative total differs from the signed total")
        main = {i.get("sku"): i.get("qty") for i in msg.get("items") or []}
        other = {i.get("sku"): i.get("qty") for i in alt.get("items") or []}
        if main == other:
            fails.append("separation: the alternative is identical to the main offer")
        return fails

    def verify_receipt(self, receipt):
        rep = Report()
        n, fails = VO.check_receipt(receipt, self.store, self.policy, self.public)
        for f in fails:
            rep.check("receipt", False, f)
        if not isinstance(receipt, dict):
            return rep
        self._schema2(receipt, rep, RECEIPT_SCHEMA)
        hist = receipt.get("history") or []
        try:
            hashes = [VO.proof_hash({"proof": h}) for h in hist]
            root = hashlib.sha256("".join(hashes).encode()).hexdigest()
        except Exception:
            hashes, root = [], None
        rep.check("receipt", receipt.get("history_root") == root, "history_root does not match the history")
        rep.check("receipt", receipt.get("history_length") == len(hist), "history_length does not match")
        seqs = [h.get("seq") for h in hist]
        rep.check("continuity", seqs == list(range(1, len(hist) + 1)), f"history seq numbers are {seqs}")
        rep.check("continuity", receipt.get("seq") == len(hist) + 1, "receipt seq does not follow its history")
        self._reservation(receipt, rep, "COMMITTED")
        rep.checks.setdefault("receipt", True)
        return rep


def _load_published(root):
    store = VO.load_store(root / "store.csv")
    policy = json.loads((root / "policy.json").read_text(encoding="utf-8"))
    return store, policy


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("log", nargs="?", help="JSONL from evaluate.py --log")
    ap.add_argument("--key", help="store public key (hex); default verifier/store_public_key.txt")
    args = ap.parse_args()
    root = HERE.parent
    store, policy = _load_published(root)
    public = VO.load_public_key(args.key)
    v = IndependentOfferVerifier(store, policy, public)
    n = bad = proofs = 0
    for line in Path(args.log).read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        t = rec.get("transcript")
        t = t.get("transcript") if isinstance(t, dict) else t
        r = v.verify_transcript(t or [])
        n += 1
        proofs += r["proofs"]
        if not r["ok"]:
            bad += 1
            print(rec.get("id"), r["failures"][:3])
    print(f"{n} negotiations, {proofs} signed proofs, {bad} with failures")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
