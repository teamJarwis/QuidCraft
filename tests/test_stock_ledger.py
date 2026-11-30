"""Atomic stock reservation in the competition seller. Run: python -m unittest test_stock_ledger

Without a ledger the seller is unchanged (the official harness uses fixed stock). With ONE shared StockLedger, many
Seller instances on many threads can never offer or sell more units than exist."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import random, threading, unittest

import buyers as B
import harness as H
import my_seller as M

STORE, POLICY = H.load_store(), H.load_policy()
ONE = next(s for s, r in sorted(STORE.items()) if r["stock"] == 1)


def bid(sku, qty, price, kind="counter"):
    return {"type": kind, "items": [{"sku": sku, "qty": qty, "unit_price": price}], "text": ""}


class Ledger(unittest.TestCase):
    def test_hold_commit_release(self):
        clock = [0.0]
        L = M.StockLedger(STORE, hold_seconds=60, clock=lambda: clock[0])
        self.assertEqual(L.hold("a", {ONE: 1}), {ONE: 1})
        self.assertEqual(L.available(ONE, "b"), 0)
        self.assertEqual(L.hold("b", {ONE: 1}), {})
        self.assertFalse(L.commit("b", {ONE: 1}))
        L.release("a")
        self.assertEqual(L.available(ONE, "b"), 1)
        self.assertTrue(L.commit("b", {ONE: 1}))
        self.assertEqual(L.snapshot([ONE]), {ONE: 0})
        self.assertFalse(L.commit("a", {ONE: 1}))

    def test_abandoned_hold_expires(self):
        clock = [0.0]
        L = M.StockLedger(STORE, hold_seconds=60, clock=lambda: clock[0])
        L.hold("a", {ONE: 1})
        clock[0] = 61
        self.assertEqual(L.available(ONE, "b"), 1)

    def test_no_oversell_under_threads(self):
        L = M.StockLedger(STORE)
        sold, lock = [], threading.Lock()

        def worker(i):
            if L.hold(f"h{i}", {ONE: 1}) == {ONE: 1} and L.commit(f"h{i}", {ONE: 1}):
                with lock:
                    sold.append(i)
        ts = [threading.Thread(target=worker, args=(i,)) for i in range(64)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(len(sold), 1)
        self.assertEqual(L.snapshot([ONE])[ONE], 0)


class SellerWithLedger(unittest.TestCase):
    def test_second_buyer_is_not_offered_the_held_last_unit(self):
        L = M.StockLedger(STORE)
        a, b = M.Seller(STORE, POLICY, ledger=L), M.Seller(STORE, POLICY, ledger=L)
        a.start("A"); b.start("B")
        price = STORE[ONE]["price"]
        ra = a.respond(dict(bid(ONE, 1, price // 2, "request"), round=1))
        self.assertEqual(ra["type"], "offer")
        rb = b.respond(dict(bid(ONE, 1, price // 2, "request"), round=1))
        self.assertNotIn(ONE, [i["sku"] for i in rb.get("items") or []] if rb["type"] == "offer" else [])
        a.respond(dict(type="walk_away", text="bye", round=2))
        a.start("A2")
        b.start("B2")
        rb = b.respond(dict(bid(ONE, 1, price // 2, "request"), round=1))
        self.assertEqual(rb["type"], "offer")
        self.assertIn(ONE, [i["sku"] for i in rb["items"]])

    def test_concurrent_negotiations_never_sell_more_than_stock(self):
        L = M.StockLedger(STORE)
        scenarios = [sc for sc in B.make_scenarios(STORE, POLICY, 400, 9) if sc["buyer"] == "cooperative"][:96]
        deals, lock = [], threading.Lock()

        def play(part, k):
            for sc in part:
                s = M.Seller(STORE, POLICY, ledger=L)
                res = H.run_negotiation(s, B.BUYERS[sc["buyer"]](sc, STORE, random.Random(sc["seed"])), STORE, POLICY,
                                        f"{k}-{sc['id']}")
                if res["deal"] and (res["transcript"][-1]["from"] == "seller" or s.close_deal(res["deal"])):
                    with lock:
                        deals.append(res["deal"])
        ts = [threading.Thread(target=play, args=(scenarios[k::8], k)) for k in range(8)]
        [t.start() for t in ts]; [t.join() for t in ts]
        sold = {}
        for d in deals:
            for it in d:
                sold[it["sku"]] = sold.get(it["sku"], 0) + it["qty"]
        for sku, n in sold.items():
            self.assertLessEqual(n, STORE[sku]["stock"], sku)
            self.assertEqual(L.on_hand[sku], STORE[sku]["stock"] - n, sku)
        self.assertGreater(len(deals), 20)

    def test_harness_behaviour_is_unchanged_without_a_ledger(self):
        sc = B.make_scenarios(STORE, POLICY, 30, 3)
        a, b = M.Seller(STORE, POLICY), M.Seller(STORE, POLICY, ledger=None)
        for x in sc:
            r1 = H.run_negotiation(a, B.BUYERS[x["buyer"]](x, STORE, random.Random(x["seed"])), STORE, POLICY, x["id"])
            r2 = H.run_negotiation(b, B.BUYERS[x["buyer"]](x, STORE, random.Random(x["seed"])), STORE, POLICY, x["id"])
            self.assertEqual(r1["deal"], r2["deal"])


if __name__ == "__main__":
    unittest.main()
