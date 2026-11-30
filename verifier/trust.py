"""Buyer-side trust layer for signed offers, using public data only (no costs, no seller code, no private key).

  KeyRegistry     the store's published key list: active, retired and revoked keys. Rotation = publish a new key and mark the
                  old one retired; revocation = mark a key revoked, after which nothing it signed is accepted.
  ReplayGuard     a buyer's memory of offers it has already seen, so an old offer (or one from another negotiation) is refused.
  verify_offer    one offer: registry status of its key, signature and arithmetic, catalogue version, stock, negotiation id,
                  sequence number, replay.
  verify_after_sale  a closed deal's receipt, checked later: key status now, whole history, final lines, stock at close.

Results are structured: {"valid": bool, "reasons": [{"check": ..., "reason": ...}]}.

What a valid result means: the signed fields are unchanged and consistent with the published catalogue and policy, signed by a
key the store currently vouches for. With the published demonstration key it does not prove who the seller is."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hashlib
import verify_offer as VO
from independent_verifier import IndependentOfferVerifier

ACTIVE, RETIRED, REVOKED = "active", "retired", "revoked"


def key_id_of(public_key_bytes):
    return hashlib.sha256(public_key_bytes).hexdigest()[:16]


class KeyRegistry:
    """Published keys. File format: {"keys": [{"key_id", "public_key" (hex), "status", "note", "successor"}]}."""

    def __init__(self, entries=None):
        self.entries = {e["key_id"]: dict(e) for e in (entries or [])}

    @classmethod
    def load(cls, path):
        return cls(json.loads(Path(path).read_text(encoding="utf-8")).get("keys", []))

    def dump(self, path):
        Path(path).write_text(json.dumps({"keys": list(self.entries.values())}, indent=1), encoding="utf-8")

    def add(self, public_key_hex, status=ACTIVE, note="", successor=None):
        kid = key_id_of(bytes.fromhex(public_key_hex))
        self.entries[kid] = {"key_id": kid, "public_key": public_key_hex, "status": status, "note": note, "successor": successor}
        return kid

    def rotate(self, old_key_id, new_public_key_hex, note="rotated"):
        new_id = self.add(new_public_key_hex, ACTIVE, note)
        if old_key_id in self.entries:
            self.entries[old_key_id].update(status=RETIRED, successor=new_id)
        return new_id

    def revoke(self, key_id, reason="compromised"):
        if key_id in self.entries:
            self.entries[key_id].update(status=REVOKED, note=reason)

    def get(self, key_id):
        return self.entries.get(key_id)


class ReplayGuard:
    """Remembers (negotiation, sequence, proof hash) of accepted offers. Persist with load/save between processes."""

    def __init__(self, seen=None):
        self.seen = set(seen or [])

    @classmethod
    def load(cls, path):
        p = Path(path)
        return cls([tuple(x) for x in json.loads(p.read_text(encoding="utf-8"))] if p.exists() else [])

    def save(self, path):
        Path(path).write_text(json.dumps(sorted(self.seen)), encoding="utf-8")

    def check_and_record(self, negotiation, seq, proof_hash):
        key = (str(negotiation), int(seq), proof_hash)
        if key in self.seen:
            return False
        self.seen.add(key)
        return True


def _public_catalogue(catalogue):
    return {k: {c: v for c, v in r.items() if c != "cost"} for k, r in catalogue.items()}


def _reasons(failures):
    out = []
    for f in failures:
        name, _, why = str(f).partition(":")
        out.append({"check": name.strip(), "reason": why.strip() or name.strip()})
    return out


def _key(registry, key_id, historical):
    """(public key bytes or None, reasons) for the key an object claims to be signed with."""
    entry = registry.get(key_id) if key_id else None
    if entry is None:
        return None, [{"check": "unknown_key", "reason": f"key {key_id} is not in the store's published key list"}]
    pub = bytes.fromhex(entry["public_key"])
    if entry["status"] == REVOKED:
        return pub, [{"check": "key_revoked", "reason": f"key {key_id} was revoked ({entry.get('note') or 'no reason published'}): nothing it signed can be relied on"}]
    if entry["status"] == RETIRED and not historical:
        return pub, [{"check": "key_retired", "reason": f"key {key_id} was rotated out (successor {entry.get('successor')}): ask for a fresh offer"}]
    return pub, []


def verify_offer(offer, registry, catalogue, policy, expected_negotiation=None, expected_sequence=None,
                 expected_catalogue_version=None, previous_offer=None, replay_guard=None, historical=False):
    proof = offer.get("proof") if isinstance(offer, dict) else None
    if not isinstance(proof, dict):
        return {"valid": False, "reasons": [{"check": "signature", "reason": "no proof attached"}]}
    pub, reasons = _key(registry, proof.get("key_id"), historical)
    if pub is None or any(r["check"] == "key_revoked" for r in reasons):
        return {"valid": False, "reasons": reasons}
    public_cat = _public_catalogue(catalogue)
    verifier = IndependentOfferVerifier(public_cat, policy, pub)
    prev_hash, prev_seq = None, 0
    if previous_offer is not None:
        _, prev_hash, prev_seq = verifier.verify_message(previous_offer, historical=True)
    elif expected_sequence is not None:
        prev_seq = expected_sequence - 1
    rep, ph, _ = verifier.verify_message(offer, prev=prev_hash, prev_seq=prev_seq, historical=True)
    reasons += _reasons(rep.failures)
    if expected_negotiation is not None and str(proof.get("negotiation")) != str(expected_negotiation):
        reasons.append({"check": "replay", "reason": f"offer belongs to negotiation {proof.get('negotiation')}, not {expected_negotiation}: an offer replayed from another session"})
    if expected_sequence is not None and proof.get("seq") != expected_sequence:
        reasons.append({"check": "replay", "reason": f"sequence {proof.get('seq')} where {expected_sequence} was expected: an old or out-of-order offer"})
    if expected_catalogue_version is not None and proof.get("catalogue_version") != expected_catalogue_version:
        reasons.append({"check": "stale_inventory", "reason": f"signed against catalogue {proof.get('catalogue_version')} (prices and stock as published then); the current version is {expected_catalogue_version}"})
    for ln in proof.get("lines") or []:
        row = catalogue.get(ln.get("sku"))
        if row is not None and isinstance(ln.get("qty"), int) and ln["qty"] > row.get("stock", 0):
            reasons.append({"check": "stale_inventory", "reason": f"{ln['sku']}: {ln['qty']} units offered but the published stock is {row.get('stock', 0)}"})
    if replay_guard is not None and not reasons and ph is not None:
        if not replay_guard.check_and_record(proof.get("negotiation"), proof.get("seq", 0), ph):
            reasons.append({"check": "replay", "reason": "this exact offer has already been seen"})
    return {"valid": not reasons, "reasons": reasons}


def verify_after_sale(receipt, registry, catalogue_at_sale, policy, accepted_lines=None):
    """A completed transaction, checked later. catalogue_at_sale: the published catalogue as it was when the deal closed.
    accepted_lines: what the buyer believes it bought ([{"sku","qty","unit_price"}]), compared with the receipt."""
    if not isinstance(receipt, dict):
        return {"valid": False, "reasons": [{"check": "receipt", "reason": "no receipt given"}]}
    pub, reasons = _key(registry, receipt.get("key_id"), historical=True)
    if pub is None or any(r["check"] == "key_revoked" for r in reasons):
        return {"valid": False, "reasons": reasons}
    verifier = IndependentOfferVerifier(_public_catalogue(catalogue_at_sale), policy, pub)
    rep = verifier.verify_receipt(receipt)
    reasons += _reasons(rep.failures)
    if accepted_lines is not None:
        got = sorted((l.get("sku"), l.get("qty"), l.get("unit_price")) for l in receipt.get("lines") or [])
        want = sorted((l.get("sku"), l.get("qty"), l.get("unit_price")) for l in accepted_lines)
        if got != want:
            reasons.append({"check": "matches", "reason": "the receipt's final lines are not what the buyer accepted"})
    for sku, left in (receipt.get("stock_at_close") or {}).items():
        row = catalogue_at_sale.get(sku)
        if row is not None and isinstance(left, int) and left > row.get("stock", 0):
            reasons.append({"check": "stale_inventory", "reason": f"{sku}: stock after the sale ({left}) is higher than the published stock before it ({row.get('stock', 0)})"})
    return {"valid": not reasons, "reasons": reasons}
