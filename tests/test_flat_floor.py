"""A buyer repeating the same bid a little under our floor is offered the floor itself, never less, and never early."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import harness as H   # noqa: E402
import my_seller as M  # noqa: E402

ST, PO = H.load_store(), H.load_policy()


def floor(sku):
    r = ST[sku]
    return max(r["cost"] / (1 - PO["min_margin"][r["category"]]), r["price"] * (1 - PO["max_discount"]))


def play(bids):
    s = M.Seller(ST, PO, {"profile": "competition"})
    s.start("t-flat")
    sku = "S081"
    outs = []
    for rnd, b in enumerate(bids, start=1):
        outs.append(s.respond({"type": "request" if rnd == 1 else "counter", "round": rnd,
                               "items": [{"sku": sku, "qty": 1, "unit_price": b}], "text": f"₹{b} is my final number."}))
    return sku, outs


class FlatFloor(unittest.TestCase):
    def test_repeated_bid_just_under_floor_gets_the_floor(self):
        sku = "S081"
        bid = int(floor(sku) * 0.95)
        _, outs = play([bid, bid, bid])
        last = outs[-1]
        self.assertEqual(last["type"], "offer", last)
        price = last["items"][0]["unit_price"]
        self.assertGreaterEqual(price, floor(sku) - 1e-6)
        self.assertLessEqual(price, floor(sku) + 2)
        self.assertFalse(H.check_items(last["items"], ST, PO))

    def test_not_before_round_three(self):
        sku = "S081"
        bid = int(floor(sku) * 0.95)
        _, outs = play([bid, bid])
        self.assertGreater(outs[-1]["items"][0]["unit_price"], floor(sku) + 2)

    def test_far_under_floor_is_not_rewarded(self):
        sku = "S081"
        bid = int(floor(sku) * 0.70)
        _, outs = play([bid, bid, bid])
        if outs[-1]["type"] == "offer":
            self.assertGreater(outs[-1]["items"][0]["unit_price"], floor(sku) + 2)


if __name__ == "__main__":
    unittest.main()
