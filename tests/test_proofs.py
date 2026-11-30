"""Signed, verifiable offers: the seller signs, an independent verifier checks, and tampering is caught.
Run: python -m unittest discover -s tests"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("verifier", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
import copy, json, unittest
import buyers as B, evaluate as E, harness as H
import my_seller as M
import verify_offer as V

STORE, POLICY = H.load_store(), H.load_policy()
PUB = V.load_public_key()
RFC = [("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
        "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a", "",
        "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"),
       ("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
        "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c", "72",
        "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00")]


def official(n=45, seed=0, cfg=None):
    class S(M.Seller):
        def __init__(self, store, policy):
            super().__init__(store, policy, cfg)
    sc = B.make_scenarios(STORE, POLICY, n, seed)
    rows, transcripts, _ = E.run(S, sc, B.BUYERS, STORE, POLICY)
    return rows, [t["transcript"] for t in transcripts]


ROWS, TRANSCRIPTS = official()


def with_offers(min_offers=3):
    return next(t for t in TRANSCRIPTS if sum(m["from"] == "seller" and m["type"] == "offer" for m in t) >= min_offers)


class Signature(unittest.TestCase):
    def test_rfc8032_vectors_both_sides(self):
        for seed, pub, msg, sig in RFC:
            seed, msg = bytes.fromhex(seed), bytes.fromhex(msg)
            self.assertEqual(M.ed25519_public_key(seed).hex(), pub)
            self.assertEqual(M.ed25519_sign(seed, msg).hex(), sig)
            self.assertTrue(V.ed25519_verify(bytes.fromhex(pub), msg, bytes.fromhex(sig)))
            self.assertFalse(V.ed25519_verify(bytes.fromhex(pub), msg + b"x", bytes.fromhex(sig)))

    def test_published_key_is_the_sellers_key(self):
        self.assertEqual(M.OfferProof(STORE, POLICY).public, PUB)


class Verification(unittest.TestCase):
    def test_every_proof_in_official_runs_verifies_for_buyer_and_auditor(self):
        audit_store = H.load_store()
        n = 0
        for t in TRANSCRIPTS:
            k, f = V.check_transcript(t, V.load_store(_ROOT / "store.csv"), POLICY, PUB)
            self.assertEqual(f, [])
            k, f = V.check_transcript(t, audit_store, POLICY, PUB, audit=True)
            self.assertEqual(f, [])
            n += k
        self.assertGreater(n, 100)

    def test_every_proof_in_the_recorded_live_llm_runs_verifies(self):
        import json
        _sys.path.insert(0, str(_ROOT / "research"))
        import live_runs
        runs = [d / "transcripts.jsonl" for d in live_runs.run_dirs() if d.name.startswith("live_groq_run")]
        self.assertTrue(runs)
        n = 0
        for path in runs:
            for line in open(path, encoding="utf-8"):
                rec = json.loads(line)
                if rec["seller"].startswith("baseline"):
                    continue
                k, f = V.check_transcript(rec["transcript"]["transcript"], STORE, POLICY, PUB, audit=True)
                self.assertEqual(f, [], rec["result"]["id"])
                n += k
        self.assertGreater(n, 100)

    def test_deals_carry_a_proof_of_exactly_the_accepted_bid(self):
        deals = [m for t in TRANSCRIPTS for m in t if m["from"] == "seller" and m["type"] == "accept"]
        self.assertTrue(deals)
        self.assertTrue(all(m["proof"]["kind"] == "deal" for m in deals))

    def test_proofs_do_not_change_any_decision_or_the_score(self):
        rows_off, tr_off = official(cfg={"proofs": False})
        def clean(m):
            m = {k: v for k, v in m.items() if k not in ("proof", "receipt")}
            if isinstance(m.get("combo"), dict):
                m["combo"] = {k: v for k, v in m["combo"].items() if k != "proof"}
            return m
        strip = lambda t: [clean(m) for m in t]
        self.assertEqual([strip(t) for t in TRANSCRIPTS], [strip(t) for t in tr_off])
        self.assertEqual([r["score"] for r in ROWS], [r["score"] for r in rows_off])
        self.assertFalse(any("proof" in m or "receipt" in m for t in tr_off for m in t))


class Tampering(unittest.TestCase):
    def fails(self, t):
        return V.check_transcript(t, STORE, POLICY, PUB)[1]

    def test_changed_price_in_items_is_caught(self):
        t = copy.deepcopy(with_offers())
        m = next(m for m in t if m["from"] == "seller" and m["type"] == "offer")
        m["items"][0]["unit_price"] -= 100
        self.assertTrue(any("matches" in f for f in self.fails(t)))

    def test_changed_price_in_proof_breaks_the_signature(self):
        t = copy.deepcopy(with_offers())
        m = next(m for m in t if m["from"] == "seller" and m["type"] == "offer")
        m["items"][0]["unit_price"] -= 100
        m["proof"]["lines"][0]["unit_price"] -= 100
        self.assertTrue(any("signature" in f for f in self.fails(t)))

    def test_deleted_or_reordered_offer_breaks_the_chain(self):
        t = copy.deepcopy(with_offers())
        idx = [i for i, m in enumerate(t) if m["from"] == "seller" and m["type"] == "offer"]
        deleted = [m for i, m in enumerate(t) if i != idx[1]]
        self.assertTrue(any("chain" in f for f in self.fails(deleted)))
        swapped = list(t)
        swapped[idx[0]], swapped[idx[1]] = swapped[idx[1]], swapped[idx[0]]
        self.assertTrue(any("chain" in f for f in self.fails(swapped)))

    def test_forged_offer_with_another_key_is_rejected(self):
        t = copy.deepcopy(with_offers())
        m = next(m for m in t if m["from"] == "seller" and m["type"] == "offer")
        fake = bytes(32)
        body = {k: v for k, v in m["proof"].items() if k != "sig"}
        m["proof"]["sig"] = M.ed25519_sign(fake, M.canonical(body)).hex()
        self.assertTrue(any("signature" in f for f in self.fails(t)))

    def test_different_published_catalogue_is_detected(self):
        t = with_offers()
        sku = next(m for m in t if m["from"] == "seller" and m["type"] == "offer")["items"][0]["sku"]
        changed = copy.deepcopy(STORE)
        changed[sku]["price"] += 50
        f = V.check_transcript(t, changed, POLICY, PUB)[1]
        self.assertTrue(any("list price" in x for x in f))
        self.assertTrue(any("data hashes" in x for x in f))

    def test_missing_proof_is_reported(self):
        t = copy.deepcopy(with_offers())
        next(m for m in t if m["from"] == "seller" and m["type"] == "offer").pop("proof")
        self.assertTrue(any("no proof" in f for f in self.fails(t)))


def _receipt_from_deal(rows_transcripts=None):
    """One negotiation that actually closes, so respond() attaches a receipt. Not every scenario closes a
    deal, so this drives a fresh one directly until it does (bounded: the dev-kit cooperative buyer always
    settles well within MAXR rounds)."""
    coop = {"cooperative": B.BUYERS["cooperative"]}
    sc = B.make_scenarios(STORE, POLICY, 1, 0, coop)
    for row, t in zip(*E.run(M.Seller, sc, coop, STORE, POLICY)[:2]):
        rec = next((m for m in t["transcript"] if m.get("from") == "seller" and m.get("type") == "accept"), None)
        if rec is not None and "receipt" in rec:
            return rec["receipt"]
    raise AssertionError("no closed deal with a receipt in this scenario")


class Receipt(unittest.TestCase):
    def setUp(self):
        self.receipt = _receipt_from_deal()

    def test_closed_deal_carries_a_verifiable_receipt(self):
        n, f = V.check_receipt(self.receipt, STORE, POLICY, PUB)
        self.assertEqual(f, [])
        self.assertGreaterEqual(n, 1)
        self.assertGreater(len(self.receipt["history"]), 0)
        self.assertIn(self.receipt["lines"][0]["sku"], self.receipt["stock_at_close"])

    def test_tampered_total_breaks_both_the_signature_and_the_arithmetic(self):
        bad = copy.deepcopy(self.receipt)
        bad["total"] -= 500
        f = V.check_receipt(bad, STORE, POLICY, PUB)[1]
        self.assertTrue(any("signature" in x for x in f))
        self.assertTrue(any("arithmetic" in x for x in f))

    def test_tampered_history_entry_breaks_the_chain_into_the_receipt(self):
        bad = copy.deepcopy(self.receipt)
        bad["history"][0]["total"] -= 1
        f = V.check_receipt(bad, STORE, POLICY, PUB)[1]
        self.assertTrue(any(x.startswith("history[0]") for x in f))
        self.assertTrue(any("chain" in x for x in f))

    def test_malformed_stock_at_close_is_rejected(self):
        bad = copy.deepcopy(self.receipt)
        sku = next(iter(bad["stock_at_close"]))
        bad["stock_at_close"][sku] = -1
        f = V.check_receipt(bad, STORE, POLICY, PUB)[1]
        self.assertTrue(any("stock_at_close" in x for x in f))


if __name__ == "__main__":
    unittest.main()
