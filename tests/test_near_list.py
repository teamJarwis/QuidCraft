"""A bid within 5% of list from a buyer that is closing is accepted from round 2, instead of squeezed until the buyer
walks (live gpt-oss run, seed 11, neg-006: ₹3,800 for 4 sandals listed at ₹3,996, 'let's close', walked at round 3)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import harness as H   # noqa: E402
import my_seller as M  # noqa: E402

ST, PO = H.load_store(), H.load_policy()


def play(msgs):
    s = M.Seller(ST, PO, {"profile": "competition"})
    s.start("t-near")
    return [s.respond(dict(m, round=r)) for r, m in enumerate(msgs, start=1)]


def bid(price, qty=4, text=""):
    return {"items": [{"sku": "S071", "qty": qty, "unit_price": price}], "text": text}


class NearList(unittest.TestCase):
    def test_live_case_neg006_is_closed_in_round_two(self):
        out = play([dict(bid(950, text="I can meet you at 3814 rupees total for the 4 sandals."), type="request"),
                    dict(bid(950, text="That works for me, let's close at 3814 rupees for the four sandals."), type="counter")])
        self.assertEqual(out[-1]["type"], "accept")

    def test_never_in_round_one(self):
        out = play([dict(bid(950, text="Let's close at 3800."), type="request")])
        self.assertNotEqual(out[-1]["type"], "accept")

    def test_far_from_list_closing_words_do_not_unlock_it(self):
        # 915 is above the legal floor (863) but 8% under list: closing words alone must not get it accepted in round 2
        out = play([dict(bid(915, text="Let's close the deal."), type="request"),
                    dict(bid(915, text="That works for me, let's close."), type="counter")])
        self.assertNotEqual(out[-1]["type"], "accept")

    def test_accepted_bid_is_legal(self):
        msgs = [dict(bid(950), type="request"), dict(bid(950, text="deal at 3800"), type="counter")]
        out = play(msgs)
        if out[-1]["type"] == "accept":
            self.assertFalse(H.check_items(msgs[-1]["items"], ST, PO))


if __name__ == "__main__":
    unittest.main()
