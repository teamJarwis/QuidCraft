"""Upgrade 7: proof-carrying offers (schema 2), verifiable receipts, IndependentOfferVerifier, tamper demo."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "verifier", "research/v523", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import hashlib, json, unittest
import buyers as B, evaluate as E, harness as H, my_seller as M
import verify_offer as VO
from independent_verifier import IndependentOfferVerifier

STORE, POLICY = H.load_store(), H.load_policy()
PUB = VO.load_public_key()
PUBLISHED = {k: {c: v for c, v in r.items() if c != "cost"} for k, r in STORE.items()}


class ProofsV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sc = B.make_scenarios(STORE, POLICY, 90, 5)
        cls.res, cls.trs, _ = E.run(M.Seller, sc, B.BUYERS, STORE, POLICY, 1)

    def test_every_offer_carries_schema_2_fields(self):
        for t in self.trs:
            for m in t["transcript"]:
                if m["from"] == "seller" and m["type"] in ("offer", "accept"):
                    p = m["proof"]
                    self.assertEqual(p["schema"], "quidcraft.offer/2")
                    for k in ("seq", "store_id", "policy_version", "catalogue_version", "margin_floor_commitments", "reservation"):
                        self.assertIn(k, p)
                    self.assertEqual(len(p["margin_floor_commitments"]), len(p["lines"]))
                    self.assertIsNone(p["reservation"]["ref"])

    def test_independent_verifier_passes_every_honest_negotiation(self):
        v = IndependentOfferVerifier(PUBLISHED, POLICY, PUB)
        for t in self.trs:
            r = v.verify_transcript(t["transcript"])
            self.assertTrue(r["ok"], r["failures"][:3])

    def test_v1_verifier_still_accepts_schema_2_proofs(self):
        for t in self.trs:
            n, fails = VO.check_transcript(t["transcript"], STORE, POLICY, PUB, audit=True)
            self.assertEqual(fails, [])

    def test_receipt_binds_whole_history(self):
        v = IndependentOfferVerifier(PUBLISHED, POLICY, PUB)
        got = 0
        for t in self.trs:
            for m in t["transcript"]:
                if m.get("receipt"):
                    got += 1
                    rc = m["receipt"]
                    self.assertEqual(rc["schema"], "quidcraft.receipt/2")
                    self.assertTrue(v.verify_receipt(rc).ok)
                    bad = json.loads(json.dumps(rc))
                    bad["history_length"] += 1
                    self.assertFalse(v.verify_receipt(bad).ok)
        self.assertGreater(got, 10)

    def test_floor_commitment_hides_the_floor_from_buyers(self):
        """The nonce comes from the SECRET signing key, not from anything in the proof, so a buyer cannot test
        candidate floors against the commitment; an auditor given the reveal can."""
        p1 = M.OfferProof(STORE, POLICY)
        p2 = M.OfferProof(STORE, POLICY)
        p2.seed = hashlib.sha256(b"another store").digest()
        self.assertNotEqual(p1.floor_nonce("n", "S004"), p2.floor_nonce("n", "S004"))
        proof = next(m["proof"] for t in self.trs for m in t["transcript"] if m["from"] == "seller" and m["type"] == "offer")
        public_text = json.dumps(proof)
        sku = proof["lines"][0]["sku"]
        self.assertNotIn(p1.floor_nonce(proof["negotiation"], sku), public_text)
        self.assertNotIn('"cost"', public_text)

    def test_tamper_demo_all_steps_as_expected(self):
        import tamper_v2
        self.assertEqual(tamper_v2.main(), 0)


class FairTrade(unittest.TestCase):
    def test_matched_buyers_are_treated_identically_and_bias_is_caught(self):
        _sys.path.insert(0, str(_ROOT / "research"))
        import fairtrade as F
        _, rows = F.FairTradeAuditor(M.Seller, STORE, POLICY).audit(40, 23)
        s = F.summarise(rows)
        self.assertEqual(s["fairness_violations"], 0)
        self.assertEqual(s["decision_consistency"], 1.0)
        _, neg = F.FairTradeAuditor(F.BiasedSeller, STORE, POLICY).audit(40, 23)
        self.assertGreater(F.summarise(neg)["fairness_violations"], 0)


if __name__ == "__main__":
    unittest.main()
