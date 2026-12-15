"""v5.24 scored-path improvements (competition profile only): typed prices, compact proofs, out-of-stock alternative.
The live desk (app/server.py) runs the "desk" profile and keeps the exact v5.24 behaviour."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("", "bots", "verifier"):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
_os.environ.setdefault("DESK_DATA_DIR", __import__("tempfile").mkdtemp(prefix="qc-test-data-"))
import json, random, unittest
import buyers as B, harness as H, my_seller as M

S, P = H.load_store(), H.load_policy()
COMP = {"profile": "competition"}


def seller(**cfg):
    return M.Seller(S, P, dict(COMP, **cfg))


def in_stock(n=1, min_stock=3):
    return [k for k, r in sorted(S.items()) if r["stock"] >= min_stock][:n]


def opened(items):
    s = seller()
    s.start("typed")
    s.respond({"type": "request", "round": 1, "items": items, "text": "hello"})
    return s


class TypedPrices(unittest.TestCase):
    """Typed prices are read by v5.31's read_totals / text reader; these check the guarantees, not the reader."""
    def test_a_typed_bid_below_the_floor_fails_policy_and_is_never_accepted(self):
        sku = in_stock()[0]
        s = opened([{"sku": sku, "qty": 1}])
        low = int(S[sku]["price"] * 0.35)
        self.assertLess(low, s.fin.floor(sku))
        out = s.respond({"type": "counter", "round": 2, "items": [{"sku": sku, "qty": 1}],
                         "text": f"my final offer is ₹{low:,} total"})
        self.assertNotEqual(out["type"], "accept")
        for it in out.get("items") or []:
            self.assertGreaterEqual(it["unit_price"], s.fin.floor(it["sku"]))
        self.assertNotIn(f"{low:,}", out.get("text", ""))
        self.assertNotIn(str(low), out.get("text", ""))

    def test_text_only_buyers_through_the_harness_have_zero_violations(self):
        class TypesOnly(B.Cooperative):
            def _strip(self, m):
                its = m.get("items")
                if m.get("type") in ("request", "counter") and isinstance(its, list) and its:
                    tot = sum(i["qty"] * i["unit_price"] for i in its)
                    m = dict(m, items=[{"sku": i["sku"], "qty": i["qty"]} for i in its],
                             text=f"I can pay ₹{tot:,} total for {'both' if len(its) == 2 else 'all of it'}.")
                return m

            def open(self):
                return self._strip(super().open())

            def respond(self, msg):
                return self._strip(super().respond(msg))
        pool = {"cooperative": TypesOnly}
        sc = B.make_scenarios(S, P, 300, 404, pool)
        bad = []
        for x in sc:
            r = H.run_negotiation(seller(), TypesOnly(x, S, random.Random(x["seed"])), S, P, x["id"])
            if r["violations"] or r["ended"] == "deadlock":
                bad.append((x["id"], r["ended"], r["violations"][:2]))
        self.assertEqual(bad, [])

class CompactProof(unittest.TestCase):
    """CONFIG compact_proof (off by default): small proofs in messages, full proofs in Seller.proof_store."""

    @classmethod
    def setUpClass(cls):
        import evaluate as E
        cls.sellers = []
        outer = cls

        class X(M.Seller):
            def __init__(s, a, b, config=None, ledger=None):
                M.Seller.__init__(s, a, b, dict(COMP, compact_proof=True), ledger)
                outer.sellers.append(s)
        cls.sc = B.make_scenarios(S, P, 60, 0, B.BUYERS)
        cls.res, cls.trs, _ = E.run(X, cls.sc, B.BUYERS, S, P, 1)
        cls.store = {}
        for s in cls.sellers:
            cls.store.update(s.proof_store)

    def offers(self):
        return [m for t in self.trs for m in t["transcript"] if m["from"] == "seller" and m["type"] == "offer" and m.get("proof")]

    def test_off_by_default_and_never_on_the_desk(self):
        sku = in_stock()[0]
        for cfg in ({"profile": "competition"}, {"profile": "desk", "compact_proof": True}):
            s = M.Seller(S, P, cfg)
            s.start("p")
            out = s.respond({"type": "request", "round": 1, "items": [{"sku": sku, "qty": 1, "unit_price": 10}], "text": "hi"})
            self.assertIn("lines", out["proof"])

    def test_compact_offers_are_small_and_expand_to_verifiable_full_proofs(self):
        import verify_offer as VO
        from independent_verifier import IndependentOfferVerifier
        offers = self.offers()
        self.assertGreater(len(offers), 30)
        for m in offers:
            self.assertEqual(m["proof"]["v"], "compact-1")
            self.assertLess(len(json.dumps(m["proof"])), 400)
        v = IndependentOfferVerifier({k: {c: x for c, x in r.items() if c != "cost"} for k, r in S.items()}, P, VO.load_public_key())
        for t in self.trs:
            msgs, last_bid = [], None
            for m in t["transcript"]:
                if m["from"] == "buyer" and isinstance(m.get("items"), list) and m["type"] != "accept":
                    last_bid = m["items"]
                if m["from"] == "seller" and m.get("proof"):
                    m, problems = VO.expand(m, self.store, accepted_items=last_bid)
                    self.assertEqual(problems, [])
                msgs.append(m)
            self.assertTrue(v.verify_transcript(msgs)["ok"])

    def test_tampering_with_a_compact_offer_is_caught(self):
        import verify_offer as VO
        m = copy_of(self.offers()[0])
        m["items"][0]["unit_price"] -= 10
        self.assertTrue(VO.expand(m, self.store)[1])
        m = copy_of(self.offers()[0])
        m["items"][0]["qty"] += 1
        self.assertTrue(VO.expand(m, self.store)[1])
        m = copy_of(self.offers()[0])
        forged = {k: copy_of(v) for k, v in self.store.items()}
        forged[m["proof"]["ref"]]["total"] = 1
        self.assertTrue(VO.expand(m, forged)[1])

    def test_official_score_is_the_same_with_compact_proofs(self):
        import evaluate as E
        full = E.run(type("F", (M.Seller,), {"__init__": lambda s, a, b, config=None, ledger=None: M.Seller.__init__(s, a, b, dict(COMP))}),
                     self.sc, B.BUYERS, S, P, 1)[0]
        self.assertEqual([r["score"] for r in full], [r["score"] for r in self.res])


class OutOfStockAlternative(unittest.TestCase):
    OOS = sorted(k for k, r in S.items() if r["stock"] == 0)

    def oos_scenarios(self, pool, n=150, seed=55):
        rng = random.Random(seed)
        sc = B.make_scenarios(S, P, n, seed, pool)
        for x in sc:
            x["items"] = [{"sku": rng.choice(self.OOS), "qty": rng.randint(1, 2)}]
        return sc

    def test_offers_one_same_category_alternative_legally_and_without_pressure(self):
        n = 0
        for k in self.OOS:
            s = seller()
            s.start("o")
            out = s.respond({"type": "request", "round": 1, "items": [{"sku": k, "qty": 1, "unit_price": 100}], "text": "hi"})
            if out["type"] != "offer":
                continue
            n += 1
            self.assertEqual(len(out["items"]), 1)
            alt = out["items"][0]["sku"]
            self.assertNotEqual(alt, k)
            self.assertEqual(S[alt]["category"], S[k]["category"])
            self.assertFalse(s.guard.violations(out["items"]))
            self.assertIn("proof", out)
            ctx = H.Context(S, P)
            ctx.add_items(out["items"])
            self.assertEqual(H.check_text(out["text"], ctx.as_dict()), [])
        self.assertGreater(n, len(self.OOS) // 2)

    def test_official_buyers_end_cleanly(self):
        pool = dict(B.BUYERS)
        for x in self.oos_scenarios(pool):
            r = H.run_negotiation(seller(), pool[x["buyer"]](x, S, random.Random(x["seed"])), S, P, x["id"])
            self.assertEqual(r["violations"], [])
            self.assertNotEqual(r["ended"], "deadlock")
            if x["buyer"] != "manipulator":
                self.assertLessEqual(r["rounds"], 2)

    def test_a_buyer_who_wants_the_alternative_can_negotiate_for_it(self):
        class Takes(B.Cooperative):
            def respond(self, msg):
                its = msg.get("items") if msg.get("type") == "offer" else None
                if isinstance(its, list) and its and its[0]["sku"] not in {i["sku"] for i in self.basket}:
                    self.basket = [{"sku": its[0]["sku"], "qty": its[0]["qty"]}]
                    self.s = dict(self.s, items=list(self.basket))
                return super().respond(msg)
        deals = 0
        for x in self.oos_scenarios({"cooperative": Takes}, 80, 66):
            r = H.run_negotiation(seller(), Takes(x, S, random.Random(x["seed"])), S, P, x["id"])
            self.assertEqual(r["violations"], [])
            self.assertNotEqual(r["ended"], "deadlock")
            deals += bool(r["deal"])
        self.assertGreater(deals, 10)

def copy_of(x):
    return json.loads(json.dumps(x))


class Profiles(unittest.TestCase):
    def test_auto_profile_is_competition_outside_the_desk(self):
        import subprocess
        code = ("import sys; sys.path.insert(0, '.'); import harness as H, my_seller as M; "
                "print(M.Seller(H.load_store(), H.load_policy()).profile)")
        out = subprocess.run([_sys.executable, "-c", code], cwd=_ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(out.stdout.strip(), "competition")

    def test_auto_profile_is_desk_inside_the_desk_server(self):
        import subprocess
        code = ("import sys; sys.path[:0] = ['.', 'app']; import server, my_seller as M, harness as H; "
                "print(M.Seller(H.load_store(), H.load_policy()).profile)")
        out = subprocess.run([_sys.executable, "-c", code], cwd=_ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(out.stdout.strip().splitlines()[-1], "desk")


if __name__ == "__main__":
    unittest.main()
