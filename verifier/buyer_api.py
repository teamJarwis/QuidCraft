"""Buyer-side verifier interface: one call, structured answer. Needs only public data (the store's public key, the
published catalogue without costs, the published policy). It never imports the seller and never sees a cost or a floor.

    from buyer_api import verify_offer
    result = verify_offer(offer, public_key, catalogue, policy,
                          expected_catalogue_version=v, expected_sequence=n, previous_offer=prev)
    if not result.valid:
        reject(result.reasons)           # [{"check": "...", "reason": "..."}, ...]

Checks: Ed25519 signature over every priced field, store id = public key, catalogue and policy versions, product and
price arithmetic, discount cap, the commitment to the minimum price is present, hash link to the previous offer, and the
two context checks below.

  expected_sequence          the position this offer must have in the negotiation (1 for the first offer). An old offer
                             replayed later has a sequence that no longer matches and is rejected as a replay.
  expected_catalogue_version the version prefix the buyer last saw published. An offer signed against another version is
                             rejected as stale.

A valid result means integrity: the signed fields are unchanged and consistent with the published data. With the
public demonstration key it does not prove who the seller is (see docs/limitations.md)."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from independent_verifier import IndependentOfferVerifier


class VerifyResult:
    def __init__(self, reasons):
        self.reasons = reasons
        self.valid = not reasons

    def __bool__(self):
        return self.valid

    def as_dict(self):
        return {"valid": self.valid, "reasons": self.reasons}


def _split(text):
    name, _, why = str(text).partition(":")
    return {"check": name.strip(), "reason": why.strip() or name.strip()}


def verify_offer(offer, public_key, catalogue, policy, expected_catalogue_version=None, expected_sequence=None,
                 previous_offer=None):
    reasons = []
    proof = offer.get("proof") if isinstance(offer, dict) else None
    if not isinstance(proof, dict):
        return VerifyResult([{"check": "signature", "reason": "no proof attached"}])
    public_catalogue = {k: {c: v for c, v in r.items() if c != "cost"} for k, r in catalogue.items()}
    verifier = IndependentOfferVerifier(public_catalogue, policy, public_key)
    prev_hash, prev_seq = None, 0
    if previous_offer is not None:
        _, prev_hash, prev_seq = verifier.verify_message(previous_offer, historical=True)
    elif expected_sequence is not None:
        prev_seq = expected_sequence - 1
    rep, _, _ = verifier.verify_message(offer, prev=prev_hash, prev_seq=prev_seq, historical=True)
    reasons += [_split(f) for f in rep.failures]
    if expected_sequence is not None and proof.get("seq") != expected_sequence:
        reasons.append({"check": "replay", "reason": f"offer has sequence {proof.get('seq')}, expected {expected_sequence}: "
                                                      "an old or out-of-order offer"})
    if expected_catalogue_version is not None and proof.get("catalogue_version") != expected_catalogue_version:
        reasons.append({"check": "stale_catalogue", "reason": f"offer is signed against catalogue {proof.get('catalogue_version')}, "
                                                                f"expected {expected_catalogue_version}"})
    return VerifyResult(reasons)
