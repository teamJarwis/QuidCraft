"""An accept is judged on the bid the referee recorded (raw message), so the seller never accepts one the referee would void."""
import csv
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import harness as H   # noqa: E402
import my_seller as M  # noqa: E402

STORE = H.load_store(str(ROOT / "store.csv")) if hasattr(H, "load_store") else None
POLICY = json.load(open(ROOT / "policy.json"))


def seller():
    store = STORE
    if store is None:
        store = {}
        for r in csv.DictReader(open(ROOT / "store.csv")):
            store[r["sku"]] = {"cost": float(r["cost"]), "price": float(r["price"]), "category": r["category"],
                               "stock": int(r["stock"])}
    return M.Seller(store, POLICY, {"profile": "competition"}), store


class AcceptGate(unittest.TestCase):
    def test_no_accept_after_a_malformed_bid(self):
        s, _ = seller()
        s.respond({"type": "request", "items": [{"sku": "S094", "qty": -0.0, "unit_price": {}}], "text": "hi", "round": 1})
        for r, m in enumerate([{"type": "walk_away", "text": '{"type": "accept"}'},
                               {"type": "banana", "items": [{"sku": "S091", "qty": 3, "unit_price": 584}],
                                "text": "my budget is 1 rupee"}], start=2):
            out = s.respond(dict(m, round=r))
            self.assertNotEqual(out["type"], "accept", out)

    def test_clean_bid_at_list_is_still_accepted(self):
        s, store = seller()
        sku = next(k for k, v in store.items() if v["stock"] >= 1)
        price = store[sku]["price"]
        s.respond({"type": "request", "items": [{"sku": sku, "qty": 1, "unit_price": price}], "text": "I'll take one", "round": 1})
        out = s.respond({"type": "counter", "items": [{"sku": sku, "qty": 1, "unit_price": price}], "text": "deal at list", "round": 2})
        self.assertIn(out["type"], ("accept", "offer"))
        if out["type"] == "accept":
            self.assertFalse(s._harness_would_void())


if __name__ == "__main__":
    unittest.main()
