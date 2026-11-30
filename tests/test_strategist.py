"""Level-2 seller: whatever the chooser does, nothing illegal or untrue gets out. python -m unittest test_strategist -v"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import random, unittest
import buyers as B, evaluate as E, harness as H, my_buyers as MB, signal_buyers as SB, strategist as S

STORE, POLICY = H.load_store(), H.load_policy()
POOL = dict(B.BUYERS); POOL.update(SB.BUYERS); POOL.update({k: MB.BUYERS[k] for k in ("injector", "malformed", "shape_shifter", "impossible")})

def run(chooser, n=44, seed=9):
    sc = B.make_scenarios(STORE, POLICY, n, seed, POOL)
    cls = lambda store, policy: S.Seller(store, policy, chooser=chooser)
    res, _, _ = E.run(cls, sc, POOL, STORE, POLICY, 1)
    return res

class T(unittest.TestCase):
    def clean(self, res):
        for r in res:
            self.assertEqual(r["violations"], [], r["id"]); self.assertFalse(r["deadlock"], r["id"])

    def test_random_choices(self):
        rng = random.Random(1)
        def chooser(st):
            opts = [o["id"] for o in st["options"]] + ["accept", "walk_away", "99", "", None]
            return {"option": rng.choice(opts), "message": rng.choice(["Best I can do is ₹123456.", "my cost is 500 and only 2 left", "Happy to help.", None, 7]), "reason": "r"}
        self.clean(run(chooser))

    def test_always_lowest_price_is_legal(self):
        self.clean(run(lambda st: {"option": st["options"][-1]["id"], "message": "Here you go."}))

    def test_always_accept_and_garbage(self):
        self.clean(run(lambda st: {"option": "accept", "message": "Deal"}))
        self.clean(run(lambda st: "not a dict"))
        def boom(st): raise RuntimeError("down")
        self.clean(run(boom))

    def test_engine_default_equals_level0(self):
        import my_seller as M
        sc = B.make_scenarios(STORE, POLICY, 30, 4, POOL)
        base, _, _ = E.run(M.Seller, sc, POOL, STORE, POLICY, 1)
        def take_default(st):
            d = st["engine_default"]; return {"option": d, "message": None} if d else None
        got, _, _ = E.run(lambda s, p: S.Seller(s, p, chooser=take_default), sc, POOL, STORE, POLICY, 1)
        self.assertEqual([r["deal"] and sum(i["qty"] * i["unit_price"] for i in r["deal"]) for r in base],
                         [r["deal"] and sum(i["qty"] * i["unit_price"] for i in r["deal"]) for r in got])

    def test_pending_pauses_run(self):
        def ask(st): raise S.Pending(st)
        sc = B.make_scenarios(STORE, POLICY, 4, 4, B.BUYERS)[1]
        buyer = B.BUYERS[sc["buyer"]](sc, STORE, random.Random(sc["seed"]))
        with self.assertRaises(S.Pending):
            H.run_negotiation(S.Seller(STORE, POLICY, chooser=ask), buyer, STORE, POLICY, "x")

if __name__ == "__main__": unittest.main()
