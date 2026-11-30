"""Upgrade 5: InventoryReservationManager under contention, expiry, duplicates, restart and several processes."""
import json
import multiprocessing as mp
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "app")]
import harness as H
import my_seller as M
from inventory import (ALREADY_COMMITTED, COMMITTED, EXPIRED, INSUFFICIENT, NOT_RESERVED, OK, RELEASED, RESERVED,
                       InventoryReservationManager, LedgerAdapter)


class Clock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


def tiny_store(units):
    return {"A1": {"sku": "A1", "name": "Widget", "category": "accessories", "brand": "B", "price": 1000, "cost": 400,
                   "stock": units},
            "B2": {"sku": "B2", "name": "Gadget", "category": "accessories", "brand": "B", "price": 2000, "cost": 900,
                   "stock": 5}}


def _proc_buyers(db, n, start_evt, out_q, pid):
    """One OS process: n buyers, each tries reserve-then-commit of one unit."""
    mgr = InventoryReservationManager(db, tiny_store(10))
    start_evt.wait()
    won = 0
    for k in range(n):
        t = mgr.reserve(f"p{pid}-b{k}", {"A1": 1})
        if t is not None and mgr.commit(t.token)[0] == OK:
            won += 1
    out_q.put(won)


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.db = os.path.join(self.dir, "inv.db")

    def _race(self, units, buyers):
        mgr = InventoryReservationManager(self.db, tiny_store(units))
        go, wins, lock = threading.Barrier(buyers), [], threading.Lock()

        def buyer(k):
            go.wait()
            t = mgr.reserve(f"buyer-{k}", {"A1": 1})
            if t is not None:
                res, _ = mgr.commit(t.token)
                if res == OK:
                    with lock:
                        wins.append(k)

        ths = [threading.Thread(target=buyer, args=(k,)) for k in range(buyers)]
        [t.start() for t in ths]
        [t.join() for t in ths]
        return mgr, wins

    def test_100_buyers_for_10_units(self):
        mgr, wins = self._race(10, 100)
        self.assertEqual(len(wins), 10)
        self.assertEqual(mgr.on_hand()["A1"], 0)
        a = mgr.audit()
        self.assertTrue(a["ok"], a)
        self.assertEqual(a["units_sold"], 10)

    def test_100_buyers_for_1_unit(self):
        mgr, wins = self._race(1, 100)
        self.assertEqual(len(wins), 1)
        self.assertEqual(mgr.on_hand()["A1"], 0)
        self.assertTrue(mgr.audit()["ok"])

    def test_concurrent_reservations_never_exceed_stock(self):
        mgr = InventoryReservationManager(self.db, tiny_store(7))
        go, got = threading.Barrier(50), []

        def r(k):
            go.wait()
            t = mgr.reserve(f"h{k}", {"A1": 1})
            if t:
                got.append(t)

        ths = [threading.Thread(target=r, args=(k,)) for k in range(50)]
        [t.start() for t in ths]
        [t.join() for t in ths]
        self.assertEqual(len(got), 7)
        self.assertEqual(mgr.available("A1"), 0)
        self.assertEqual(mgr.on_hand()["A1"], 7)

    def test_duplicate_commit_is_idempotent(self):
        mgr = InventoryReservationManager(self.db, tiny_store(3))
        t = mgr.reserve("x", {"A1": 2})
        self.assertEqual(mgr.commit(t.token, commit_key="order-1")[0], OK)
        self.assertEqual(mgr.commit(t.token, commit_key="order-1")[0], ALREADY_COMMITTED)
        self.assertEqual(mgr.commit(t.token)[0], ALREADY_COMMITTED)
        t2 = mgr.reserve("y", {"A1": 1})
        self.assertEqual(mgr.commit(t2.token, commit_key="order-1")[0], ALREADY_COMMITTED)
        self.assertEqual(mgr.on_hand()["A1"], 1)
        self.assertTrue(mgr.audit()["ok"])

    def test_concurrent_duplicate_commits(self):
        mgr = InventoryReservationManager(self.db, tiny_store(5))
        t = mgr.reserve("x", {"A1": 3})
        go, res = threading.Barrier(20), []
        ths = [threading.Thread(target=lambda: (go.wait(), res.append(mgr.commit(t.token)[0]))) for _ in range(20)]
        [x.start() for x in ths]
        [x.join() for x in ths]
        self.assertEqual(res.count(OK), 1)
        self.assertEqual(res.count(ALREADY_COMMITTED), 19)
        self.assertEqual(mgr.on_hand()["A1"], 2)

    def test_expiry_releases_stock_and_blocks_late_commit(self):
        clock = Clock()
        mgr = InventoryReservationManager(self.db, tiny_store(1), hold_seconds=60, clock=clock)
        t = mgr.reserve("slow", {"A1": 1})
        self.assertIsNone(mgr.reserve("other", {"A1": 1}))
        clock.t += 61
        self.assertEqual(mgr.available("A1"), 1)
        t2 = mgr.reserve("other", {"A1": 1})
        self.assertIsNotNone(t2)
        self.assertEqual(mgr.commit(t.token)[0], NOT_RESERVED)
        self.assertEqual(mgr.get(t.token).state, EXPIRED)
        self.assertEqual(mgr.commit(t2.token)[0], OK)
        self.assertEqual(mgr.on_hand()["A1"], 0)

    def test_expire_stale_marks_audit_trail(self):
        clock = Clock()
        mgr = InventoryReservationManager(self.db, tiny_store(4), hold_seconds=10, clock=clock)
        for k in range(3):
            mgr.reserve(f"a{k}", {"A1": 1})
        clock.t += 11
        self.assertEqual(mgr.expire_stale(), 3)
        self.assertEqual(mgr.audit()["reservations"].get(EXPIRED), 3)

    def test_abandoned_negotiations_recovered_on_restart(self):
        mgr = InventoryReservationManager(self.db, tiny_store(2))
        mgr.reserve("chat-1", {"A1": 1})
        t = mgr.reserve("chat-2", {"A1": 1})
        mgr.commit(t.token)
        self.assertEqual(mgr.available("A1"), 0)
        del mgr
        again = InventoryReservationManager(self.db, tiny_store(2))
        self.assertEqual(again.on_hand()["A1"], 1)
        released, _ = again.recover()
        self.assertEqual(released, 1)
        self.assertEqual(again.available("A1"), 1)
        self.assertTrue(again.audit()["ok"])

    def test_release_and_all_or_nothing(self):
        mgr = InventoryReservationManager(self.db, tiny_store(1))
        self.assertIsNone(mgr.reserve("x", {"A1": 1, "B2": 9}))
        self.assertEqual(mgr.available("A1"), 1)
        t = mgr.reserve("x", {"A1": 1, "B2": 2})
        self.assertTrue(mgr.release(t.token))
        self.assertFalse(mgr.release(t.token))
        self.assertEqual(mgr.get(t.token).state, RELEASED)
        self.assertEqual(mgr.commit(t.token)[0], NOT_RESERVED)

    def test_new_reservation_replaces_holders_previous_one(self):
        mgr = InventoryReservationManager(self.db, tiny_store(3))
        t1 = mgr.reserve("x", {"A1": 2})
        t2 = mgr.reserve("x", {"A1": 3})
        self.assertIsNotNone(t2)
        self.assertEqual(mgr.get(t1.token).state, RELEASED)
        self.assertEqual(mgr.token_for("x"), t2.token)

    def test_several_processes_share_one_database(self):
        InventoryReservationManager(self.db, tiny_store(10))
        ctx = mp.get_context("fork" if hasattr(os, "fork") else "spawn")
        start, q = ctx.Event(), ctx.Queue()
        procs = [ctx.Process(target=_proc_buyers, args=(self.db, 25, start, q, p)) for p in range(4)]
        [p.start() for p in procs]
        start.set()
        [p.join(60) for p in procs]
        won = sum(q.get(timeout=5) for _ in procs)
        mgr = InventoryReservationManager(self.db, tiny_store(10))
        self.assertEqual(won, 10)
        self.assertEqual(mgr.on_hand()["A1"], 0)
        self.assertTrue(mgr.audit()["ok"])

    def test_legacy_inventory_json_migrates(self):
        mgr = InventoryReservationManager(self.db, tiny_store(10), initial_stock={"A1": 7})
        self.assertEqual(mgr.on_hand()["A1"], 7)
        self.assertTrue(mgr.audit()["ok"])

    def test_competition_seller_uses_it_as_its_ledger(self):
        store, policy = H.load_store(), H.load_policy()
        sku = next(s for s, r in store.items() if r["stock"] == 1)
        mgr = InventoryReservationManager(self.db, store)
        led = LedgerAdapter(mgr)
        a, b = M.Seller(store, policy, ledger=led), M.Seller(store, policy, ledger=led)
        a.start("A")
        b.start("B")
        p = store[sku]["price"]
        oa = a.respond({"type": "request", "round": 1, "items": [{"sku": sku, "qty": 1, "unit_price": int(p * .7)}]})
        ob = b.respond({"type": "request", "round": 1, "items": [{"sku": sku, "qty": 1, "unit_price": int(p * .7)}]})
        self.assertEqual(oa["type"], "offer")
        self.assertNotIn(sku, [i["sku"] for i in ob.get("items") or []])
        self.assertTrue(a.close_deal(oa["items"]))
        self.assertEqual(mgr.on_hand()[sku], 0)
        self.assertTrue(mgr.audit()["ok"])


if __name__ == "__main__":
    unittest.main()
