"""The buyer-side verifier interface: valid, tampered, replayed, stale-catalogue and wrong-key offers, with structured
reasons, using public data only.    python -m unittest test_buyer_verifier"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("verifier", "bots", "research", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import copy, unittest
import harness as H
import my_seller as M
import verify_offer as V
from buyer_api import verify_offer

STORE, POLICY = H.load_store(), H.load_policy()
PUB = V.load_public_key()


def negotiation():
    s = M.Seller(STORE, POLICY); s.start("api-1")
    out = []
    for r, price in ((1, 2500), (2, 2700), (3, 2900)):
        out.append(s.respond({"type": "request" if r == 1 else "counter", "round": r, "text": "hi",
                              "items": [{"sku": "S100", "qty": 1, "unit_price": price}]}))
    return [o for o in out if o.get("type") == "offer"]


class BuyerVerifier(unittest.TestCase):
    def setUp(self):
        self.offers = negotiation()
        self.version = self.offers[0]["proof"]["catalogue_version"]

    def test_valid_offer_passes_with_public_data_only(self):
        r = verify_offer(self.offers[0], PUB, STORE, POLICY, self.version, self.offers[0]["proof"]["seq"])
        self.assertTrue(r.valid, r.reasons)
        self.assertEqual(r.reasons, [])

    def test_changed_price_is_rejected_with_a_reason(self):
        bad = copy.deepcopy(self.offers[0]); bad["items"][0]["unit_price"] -= 100
        r = verify_offer(bad, PUB, STORE, POLICY, self.version)
        self.assertFalse(r.valid)
        self.assertTrue(r.reasons and all({"check", "reason"} <= set(x) for x in r.reasons))

    def test_changed_quantity_is_rejected(self):
        bad = copy.deepcopy(self.offers[0]); bad["items"][0]["qty"] += 1
        self.assertFalse(verify_offer(bad, PUB, STORE, POLICY, self.version).valid)

    def test_replayed_old_offer_is_rejected_by_sequence(self):
        old = self.offers[0]
        later_expected = self.offers[-1]["proof"]["seq"]
        r = verify_offer(old, PUB, STORE, POLICY, self.version, expected_sequence=later_expected)
        self.assertFalse(r.valid)
        self.assertIn("replay", [x["check"] for x in r.reasons])

    def test_stale_catalogue_version_is_rejected(self):
        r = verify_offer(self.offers[0], PUB, STORE, POLICY, expected_catalogue_version="0" * 16)
        self.assertFalse(r.valid)
        self.assertIn("stale_catalogue", [x["check"] for x in r.reasons])

    def test_wrong_public_key_is_rejected(self):
        other = bytes(32)
        self.assertFalse(verify_offer(self.offers[0], other, STORE, POLICY, self.version).valid)

    def test_missing_proof_is_rejected(self):
        bad = copy.deepcopy(self.offers[0]); bad.pop("proof")
        self.assertFalse(verify_offer(bad, PUB, STORE, POLICY).valid)

    def test_costs_are_never_needed_or_returned(self):
        r = verify_offer(self.offers[0], PUB, STORE, POLICY, self.version)
        self.assertNotIn("cost", str(r.as_dict()).lower())


if __name__ == "__main__":
    unittest.main()
