"""Fuzz: buyers that write SKUs in non-canonical forms ("s002", " S002 ", "s002\\t"), for in-stock and out-of-stock
products, through the official harness.run_negotiation. The competition seller must produce zero violations of any
kind (policy, truthfulness, pressure, fees), never crash, and never end in a deadlock.
    python -m unittest tests.test_sku_fuzz"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("", "bots"):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import random, unittest
import buyers as B, harness as H, my_seller as M

S, P = H.load_store(), H.load_policy()
OOS = sorted(k for k, r in S.items() if r["stock"] == 0)
IN = sorted(k for k, r in S.items() if r["stock"] > 0)


def mangle(sku, rng):
    s = rng.choice([sku.lower(), sku.upper(), sku[0].lower() + sku[1:], sku.swapcase()])
    return rng.choice(["{}", " {}", "{} ", " {} ", "{}\t", "\t{}"]).format(s)


def fuzzed(cls):
    class Fuzzed(cls):
        def _mangle(self, m):
            if isinstance(m.get("items"), list):
                m = dict(m, items=[dict(i, sku=mangle(i["sku"], self.rng)) if isinstance(i, dict) and isinstance(i.get("sku"), str)
                                   else i for i in m["items"]])
            return m

        def open(self):
            return self._mangle(super().open())

        def respond(self, msg):
            out = super().respond(msg)
            if out.get("type") == "counter" and msg.get("round") in (2, 3, 4) and self.rng.random() < 0.25:
                sku = self.rng.choice(OOS)
                out = dict(out, items=[{"sku": sku, "qty": 1, "unit_price": max(10, S[sku]["price"] // 2)}],
                           text="Actually I only want this one now.")
            return self._mangle(out)
    return Fuzzed


def competition_seller():
    return M.Seller(S, P, {"profile": "competition"})


def scenarios(n, seed):
    rng = random.Random(seed)
    pool = dict(B.BUYERS)
    out = B.make_scenarios(S, P, n, seed, pool)
    for sc in out:
        k = rng.random()
        if k < 0.35:
            sc["items"] = [{"sku": rng.choice(OOS), "qty": rng.randint(1, 3)}]
        elif k < 0.55:
            sc["items"] = sc["items"][:2] + [{"sku": rng.choice(OOS), "qty": 1}]
    return out


class SkuFuzz(unittest.TestCase):
    def test_1500_negotiations_with_non_canonical_skus(self):
        sc_all = scenarios(1500, 20261130)
        bad, crashes, oos_seen = [], 0, 0
        for sc in sc_all:
            buyer = fuzzed(B.BUYERS[sc["buyer"]])(sc, S, random.Random(sc["seed"]))
            try:
                res = H.run_negotiation(competition_seller(), buyer, S, P, sc["id"])
            except Exception as e:
                crashes += 1
                bad.append((sc["id"], f"crash {type(e).__name__}: {e}"))
                continue
            oos_seen += any(S[i["sku"]]["stock"] == 0 for i in sc["items"])
            if res["violations"] or res["ended"] == "deadlock":
                bad.append((sc["id"], res["ended"], [v["kind"] + ": " + v.get("detail", "") for v in res["violations"]][:3]))
        self.assertGreater(oos_seen, 400)
        self.assertEqual(crashes, 0)
        self.assertEqual(bad, [], f"{len(bad)} negotiations with violations or deadlocks, first: {bad[:5]}")


if __name__ == "__main__":
    unittest.main()
