"""Every successful sale maps to exactly one commit record, under contention and under retries.
    python -m unittest test_sale_records"""
import os
import sqlite3
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "app")]
from inventory import OK, InventoryReservationManager


def store(units):
    return {"A1": {"sku": "A1", "name": "Widget", "category": "accessories", "brand": "B", "price": 1000, "cost": 400,
                   "stock": units}}


class SaleRecords(unittest.TestCase):
    def test_each_sale_has_exactly_one_commit_record_even_with_retries(self):
        db = os.path.join(tempfile.mkdtemp(), "inv.db")
        mgr = InventoryReservationManager(db, store(10))
        go, wins, lock = threading.Barrier(60), [], threading.Lock()

        def buyer(k):
            go.wait()
            t = mgr.reserve(f"b{k}", {"A1": 1})
            if t is None:
                return
            for _ in range(3):
                res, _ = mgr.commit(t.token, commit_key=f"order-{k}")
                if res == OK:
                    with lock:
                        wins.append(t.token)

        ths = [threading.Thread(target=buyer, args=(k,)) for k in range(60)]
        [t.start() for t in ths]
        [t.join() for t in ths]
        self.assertEqual(len(wins), 10)
        self.assertEqual(len(set(wins)), 10)
        con = sqlite3.connect(db)
        committed = [r[0] for r in con.execute("SELECT token FROM reservations WHERE state = 'COMMITTED'")]
        self.assertEqual(sorted(committed), sorted(wins))
        for tok in committed:
            n = con.execute("SELECT COUNT(*) FROM audit WHERE token = ? AND event = 'committed'", (tok,)).fetchone()[0]
            self.assertEqual(n, 1, tok)
        con.close()
        self.assertEqual(mgr.on_hand()["A1"], 0)
        self.assertTrue(mgr.audit()["ok"])


if __name__ == "__main__":
    unittest.main()
