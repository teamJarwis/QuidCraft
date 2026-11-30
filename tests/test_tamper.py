"""Signed offers against forgery: every tamper in verifier/tampering.py is caught by the buyer-side verifier, honest
offers always pass, and buyers that check behave exactly like the kit's buyers when the seller is honest.
    python -m unittest test_tamper"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("verifier", "bots", "research", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import random, unittest
import buyers as B
import evaluate as E
import harness as H
import my_seller as M
import verify_offer as V
import verifying_buyer as VB
import tamper_demo as TD
from tampering import TAMPERS

STORE, POLICY = H.load_store(), H.load_policy()
PUBLIC = VB.published(STORE)
PUB = V.load_public_key()


def two_offers():
    s = M.Seller(STORE, POLICY); s.start("t-1")
    a = s.respond({"type": "request", "items": [{"sku": "S100", "qty": 1, "unit_price": 2500}], "text": "hi", "round": 1})
    b = s.respond({"type": "counter", "items": [{"sku": "S100", "qty": 1, "unit_price": 2700}], "text": "more?", "round": 2})
    return a, b


class Tamper(unittest.TestCase):
    def test_honest_offers_verify_with_public_data_only(self):
        a, b = two_offers()
        self.assertEqual(V.check_proof(a, PUBLIC, POLICY, PUB, None), [])
        self.assertEqual(V.check_proof(b, PUBLIC, POLICY, PUB, V.proof_hash(a)), [])
        self.assertTrue(all("cost" not in r for r in PUBLIC.values()))

    def test_every_tamper_is_caught(self):
        s = M.Seller(STORE, POLICY); s.start("t-0")
        other = s.respond({"type": "request", "items": [{"sku": "S005", "qty": 1, "unit_price": 100}], "text": "", "round": 1})
        a, b = two_offers()
        for kind, f in TAMPERS.items():
            bad = f(b, older=other)
            fails = V.check_proof(bad, PUBLIC, POLICY, PUB, V.proof_hash(a))
            self.assertTrue(fails, kind)
            self.assertNotEqual(b, bad, kind)
            self.assertEqual(V.check_proof(b, PUBLIC, POLICY, PUB, V.proof_hash(a)), [], kind)

    def test_dishonest_store_is_caught_without_the_signature(self):
        a, b = two_offers()
        for kind, check in (("store_fake_saving", "list price"), ("store_hidden_fee", "arithmetic")):
            fails = V.check_proof(TAMPERS[kind](b), PUBLIC, POLICY, PUB, V.proof_hash(a))
            self.assertFalse(any(x.startswith("signature") for x in fails), kind)
            self.assertTrue(any(x.startswith(check) for x in fails), kind)

    def test_checking_buyers_are_identical_against_an_honest_seller(self):
        sc = B.make_scenarios(STORE, POLICY, 30, 3)
        plain, checked = TD.play(M.Seller(STORE, POLICY), B.BUYERS, sc), TD.play(M.Seller(STORE, POLICY), VB.BUYERS, sc)
        for (p, rp, _), (c, rc, b) in zip(plain, checked):
            self.assertEqual((p["deal"], p["ended"], p["rounds"]), (c["deal"], c["ended"], c["rounds"]))
            self.assertIsNone(b.rejected)

    def test_checking_buyer_refuses_an_altered_offer_in_the_same_round(self):
        sc = B.make_scenarios(STORE, POLICY, 15, 4)
        relay = TD.Relay(M.Seller(STORE, POLICY), "hidden_fee")
        for s, res, b in TD.play(relay, VB.BUYERS, sc):
            if s["id"] in relay.rounds:
                self.assertTrue(b.rejected)
                self.assertEqual(res["rounds"], relay.rounds[s["id"]] + 1)
                self.assertIsNone(res["deal"])


if __name__ == "__main__":
    unittest.main()
