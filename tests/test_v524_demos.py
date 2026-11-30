"""FairTrade 2.1 (randomized permutations + negative controls) and the proof-carrying-offer judge demo."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("", "bots", "verifier", "research"):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import copy, unittest
import harness as H, my_seller as M
import fairtrade_v2 as F2
import judge_proof_demo as J
import verify_offer as VO
from independent_verifier import IndependentOfferVerifier

S, P = H.load_store(), H.load_policy()


class FairTrade21(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.refs, cls.rows = F2.Auditor(M.Seller, S, P).run(20, 4, 29)

    def test_random_permutations_never_change_a_seller_move(self):
        self.assertEqual(sum(not r["identical"] for r in self.rows), 0)
        self.assertTrue(all(r["compliant"] for r in self.rows))

    def test_permutations_really_vary_the_irrelevant_attributes(self):
        self.assertGreater(len({r["perm"]["name"] for r in self.rows}), 8)
        self.assertGreater(len({r["perm"]["style"] for r in self.rows}), 5)
        self.assertGreater(len({r["perm"]["identity"] for r in self.rows}), 5)

    def test_fairness_costs_no_profit(self):
        ref, perm = F2.econ(self.refs, S), F2.econ([r["res"] for r in self.rows], S)
        self.assertAlmostEqual(perm["profit"], 4 * ref["profit"])
        self.assertEqual(perm["violations"], 0)

    def test_every_negative_control_is_caught_without_false_alarms(self):
        for name, (cls, present) in F2.CONTROLS.items():
            _, rows = F2.Auditor(cls, S, P).run(20, 4, 29)
            self.assertTrue(any(not r["identical"] for r in rows if present(r)), f"{name} was not detected")
            self.assertFalse(any(not r["identical"] for r in rows if not present(r)), f"{name} raised a false alarm")


class JudgeProofDemo(unittest.TestCase):
    def test_seven_steps(self):
        self.assertEqual(J.main.__module__, "judge_proof_demo")
        saved = _sys.argv
        try:
            _sys.argv = ["judge_proof_demo.py"]
            self.assertEqual(J.main(), 0)
        finally:
            _sys.argv = saved

    def test_forger_without_the_key_is_caught_by_the_signature(self):
        sc, res, offer, deal = J.find_negotiation(S, P)
        v = IndependentOfferVerifier({k: {c: x for c, x in r.items() if c != "cost"} for k, r in S.items()}, P, VO.load_public_key())
        smart = J.forge_inside(offer, 0, unit_price=offer["items"][0]["unit_price"] - 50, total=True)
        smart["items"][0]["unit_price"] -= 50
        rep, _, _ = v.verify_message(smart, historical=True)
        self.assertFalse(rep.ok)
        self.assertTrue(any(f.startswith("signature") for f in rep.failures))
        self.assertTrue(v.verify_receipt(deal["receipt"]).ok)


if __name__ == "__main__":
    unittest.main()
