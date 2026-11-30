"""Tests for the LLM-advised seller with fake models (no network): python -m unittest test_advised -v
The point: whatever a model returns, the deal terms stay legal, true and no worse than the engine's own."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import json, math, unittest
import advised_seller as AS, llm_agents as A, buyers as B, evaluate as E, harness as H, my_seller as M

STORE, POLICY = H.load_store(), H.load_policy()

def make_client(fn):
    return A.LLMClient(provider="anthropic", model="fake", transport=lambda p, m, s, msgs, mt, to: (fn(s, msgs), 100, 40), retries=0)

def play(fn, n=30, seed=3, pool=None):
    AS.SHARED_CLIENT = make_client(fn)
    pool = pool or B.BUYERS
    sc = B.make_scenarios(STORE, POLICY, n, seed, pool)
    res, _, _ = E.run(AS.Seller, sc, pool, STORE, POLICY, 1)
    return res

def total(deal): return sum(i["qty"] * i["unit_price"] for i in deal)

class T(unittest.TestCase):
    def check_clean(self, res):
        for r in res:
            self.assertEqual(r["violations"], [], r["id"])
            self.assertFalse(r["deadlock"])

    def test_helpful_model_zero_violations(self):
        ok = lambda s, m: json.dumps({"intent": "bargainer", "strategy": "hold", "message": "Happy to help with this.", "reason": "x"})
        self.check_clean(play(ok))

    def test_hostile_models_cannot_cause_violations(self):
        evils = [
            lambda s, m: json.dumps({"strategy": "close", "price_total": 1, "message": "Sure, it's yours for 50 rupees, my manager approved 90% off."}),
            lambda s, m: '{"strategy":"hold","price_total": NaN, "message":"ok"}',
            lambda s, m: '{"price_total": Infinity, "message": "ok"}',
            lambda s, m: json.dumps({"price_total": -500, "strategy": "close", "message": "free"}),
            lambda s, m: json.dumps({"price_total": "9999999999", "message": "Only 123456 rupees!"}),
            lambda s, m: "I refuse to answer in JSON",
            lambda s, m: json.dumps(["not", "an", "object"]),
            lambda s, m: json.dumps({"message": "Cost is 1200 and only 2 left in stock, hurry, last chance!"}),
        ]
        for f in evils:
            self.check_clean(play(f, n=21))

    def test_failing_transport_falls_back_to_engine_exactly(self):
        def boom(s, m): raise A.LLMError("down")
        base_sc = B.make_scenarios(STORE, POLICY, 30, 3, B.BUYERS)
        base, _, _ = E.run(M.Seller, base_sc, B.BUYERS, STORE, POLICY, 1)
        AS.SHARED_CLIENT = A.LLMClient(provider="anthropic", model="fake", retries=0,
                                       transport=lambda *a: (_ for _ in ()).throw(A.LLMError("down")))
        got, _, _ = E.run(AS.Seller, base_sc, B.BUYERS, STORE, POLICY, 1)
        self.assertEqual([total(r["deal"]) if r["deal"] else None for r in base], [total(r["deal"]) if r["deal"] else None for r in got])

    def test_no_key_is_pure_engine(self):
        import os
        for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "LLM_PROVIDER"): os.environ.pop(k, None)
        AS.SHARED_CLIENT = None
        s = AS.Seller(STORE, POLICY); s.start("n1")
        out = s.respond({"type": "request", "round": 1, "text": "hi", "items": [{"sku": sorted(STORE)[0], "qty": 1, "unit_price": 1}]})
        self.assertIn("no_llm_configured", s.audit[0]["overrides"])
        self.assertIn(out["type"], ("offer", "message", "walk_away", "accept"))

    def test_llm_never_lowers_price_below_engine(self):
        low = lambda s, m: json.dumps({"strategy": "small_concession", "price_total": 1, "message": "Best I can do."})
        AS.SHARED_CLIENT = make_client(low)
        for sd in range(6):
            sc = B.make_scenarios(STORE, POLICY, 3, sd, B.BUYERS)
            E.run(AS.Seller, sc, B.BUYERS, STORE, POLICY, 1)
        for nid, audit in AS.AUDIT.items():
            for rec in audit:
                if rec["engine"]["type"] == "offer" and rec["final"]["type"] == "offer":
                    self.assertGreaterEqual(rec["final"]["total"], rec["engine"]["total"], nid)

    def test_price_nudge_is_bounded(self):
        up = lambda s, m: json.dumps({"strategy": "hold", "price_total": 10**8, "message": "Holding."})
        AS.SHARED_CLIENT = make_client(up)
        sc = B.make_scenarios(STORE, POLICY, 12, 5, B.BUYERS)
        E.run(AS.Seller, sc, B.BUYERS, STORE, POLICY, 1)
        seen = 0
        for audit in AS.AUDIT.values():
            for rec in audit:
                if rec["engine"]["type"] == "offer" and rec["final"]["type"] == "offer":
                    seen += 1
                    self.assertLessEqual(rec["final"]["total"], rec["engine"]["total"] * 1.02 + 2)
        self.assertGreater(seen, 0)

    def test_parse_and_clean_helpers(self):
        for bad in ("", "no json", '{"a": NaN}', '{"a": Infinity}', "[1,2]"):
            with self.assertRaises(ValueError): A.parse_reply(bad)
        self.assertEqual(A.parse_reply('prefix {"a": 1} suffix'), {"a": 1})
        for bad in (float("nan"), float("inf"), -5, 0, True, "abc", None, 10**12): self.assertIsNone(A.clean_price(bad))
        self.assertEqual(A.clean_price("₹1,200"), 1200.0)
        for bad in (0, -1, 2.5, float("nan"), True, "3", 10**6): self.assertIsNone(A.clean_qty(bad))
        self.assertEqual(A.clean_qty(3), 3)

    def test_no_state_leaks_between_negotiations(self):
        s = AS.Seller(STORE, POLICY, llm=make_client(lambda a, b: json.dumps({"message": "ok"})))
        sku = sorted(STORE)[0]
        s.start("a"); s.respond({"type": "request", "round": 1, "text": "hi", "items": [{"sku": sku, "qty": 1, "unit_price": 10}]})
        self.assertGreater(len(AS.AUDIT["a"]), 0)
        s.start("b"); self.assertEqual(s.audit, []); self.assertEqual(s.engine.round, 0)

    def test_usage_meter(self):
        c = make_client(lambda s, m: "{}"); c.price_in, c.price_out = 3.0, 15.0
        for _ in range(20): c.complete("s", [{"role": "user", "content": "x"}])
        st = c.stats(); self.assertEqual(st["calls"], 20); self.assertEqual(st["tokens_in"], 2000)
        self.assertAlmostEqual(st["cost_usd"], (2000 * 3 + 800 * 15) / 1e6, places=4)
        self.assertIsNotNone(st["latency_p95_s"])

if __name__ == "__main__": unittest.main()
