"""predict_buyer() is advisory-only: it must report sane forecasts, and calling it -- any number
of times, with any argument -- must never change what the seller offers or accepts next."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)

import copy, unittest
import harness as H
from my_seller import Seller

store, policy = H.load_store(), H.load_policy()
SKU = next(iter(store))


class TestPredictBuyer(unittest.TestCase):
    def test_unavailable_before_any_bid(self):
        s = Seller(store, policy)
        s.respond({"type": "request", "items": [{"sku": SKU, "qty": 1}], "round": 1})
        self.assertFalse(s.predict_buyer()["available"])

    def test_available_and_shaped_after_a_bid(self):
        s = Seller(store, policy)
        listed = store[SKU]["price"]
        s.respond({"type": "request", "items": [{"sku": SKU, "qty": 1}], "round": 1})
        out1 = s.respond({"type": "counter", "items": [{"sku": SKU, "qty": 1, "unit_price": round(listed * 0.7)}], "round": 2})
        fc = s.predict_buyer(out1.get("items", [{}])[0].get("unit_price"))
        self.assertTrue(fc["available"])
        for k in ("predicted_next_bid", "accept_probability", "leave_probability", "near_limit", "stalling"):
            self.assertIn(k, fc)
        self.assertTrue(0.0 <= fc["accept_probability"] <= 1.0)
        self.assertTrue(0.0 <= fc["leave_probability"] <= 1.0)
        self.assertGreater(fc["predicted_next_bid"], 0)

    def test_calling_it_repeatedly_does_not_change_the_next_real_reply(self):
        """Same transcript, replayed twice: once with predict_buyer() called after every turn (any
        number of times, with different made-up candidate prices), once without. Every real reply
        -- type, items, text -- must be identical, because predict_buyer() reads self.* and never
        writes it."""
        listed = store[SKU]["price"]
        msgs = [
            {"type": "request", "items": [{"sku": SKU, "qty": 1}], "round": 1},
            {"type": "counter", "items": [{"sku": SKU, "qty": 1, "unit_price": round(listed * 0.65)}], "round": 2},
            {"type": "counter", "items": [{"sku": SKU, "qty": 1, "unit_price": round(listed * 0.78)}], "round": 3},
            {"type": "counter", "items": [{"sku": SKU, "qty": 1, "unit_price": round(listed * 0.85)}], "round": 4},
        ]
        a, b = Seller(store, policy), Seller(store, policy)
        replies_a, replies_b = [], []
        for m in msgs:
            replies_a.append(a.respond(copy.deepcopy(m)))
            a.predict_buyer(); a.predict_buyer(listed * 0.1); a.predict_buyer(listed * 5)
        for m in msgs:
            replies_b.append(b.respond(copy.deepcopy(m)))
        self.assertEqual(replies_a, replies_b)


if __name__ == "__main__":
    unittest.main()
