"""keep_max: a product the buyer removes is offered back at most keep_max times (default 3), each time in words, and
then dropped for good. Nothing the buyer never asked for is ever added."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
if str(_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_ROOT))
_os.chdir(_ROOT)
import unittest
import harness as H, my_seller as M

S, P = H.load_store(), H.load_policy()


def two_products():
    skus = [k for k, r in sorted(S.items()) if r["stock"] >= 3][:2]
    return skus[0], skus[1]


def bid(skus, ratio=0.55):
    return [{"sku": k, "qty": 1, "unit_price": int(S[k]["price"] * ratio)} for k in skus]


class KeepMax(unittest.TestCase):
    def play(self, keep_max):
        a, b = two_products()
        s = M.Seller(S, P, {"keep_max": keep_max})
        s.start("keep")
        offers = [s.respond({"type": "request", "round": 1, "items": bid([a, b]), "text": "hi"})]
        offers.append(s.respond({"type": "counter", "round": 2, "items": bid([a, b], 0.58), "text": "a bit lower?"}))
        for r in range(3, 8):
            offers.append(s.respond({"type": "counter", "round": r, "items": bid([a], 0.6 + 0.01 * r), "text": "only the first one"}))
        return a, b, offers[2:]

    def test_default_offers_a_removed_product_back_three_times_then_follows(self):
        self.assertEqual(M.CONFIG["keep_max"], 3)
        a, b, after = self.play(3)
        with_b = [o for o in after if o["type"] == "offer" and b in {i["sku"] for i in o["items"]}]
        self.assertEqual(len(with_b), 3)
        for o in with_b:
            self.assertIn("you can keep", o["text"])
        later = [o for o in after[3:] if o["type"] == "offer"]
        self.assertTrue(later and all(b not in {i["sku"] for i in o["items"]} for o in later))

    def test_keep_max_one_offers_back_once(self):
        a, b, after = self.play(1)
        self.assertEqual(sum(1 for o in after if o["type"] == "offer" and b in {i["sku"] for i in o["items"]}), 1)

    def test_never_adds_a_product_the_buyer_did_not_ask_for(self):
        a, b, after = self.play(2)
        for o in after:
            if o["type"] == "offer":
                self.assertLessEqual({i["sku"] for i in o["items"]}, {a, b})


if __name__ == "__main__":
    unittest.main()
