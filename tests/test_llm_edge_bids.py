"""Bids an LLM buyer sends that the referee cannot accept as sent: a price above list (often the line total put in
unit_price), a price written as text, and haggling in words with no price. Played through the unmodified harness."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
if str(_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_ROOT))
_os.chdir(_ROOT)
import copy, unittest
import harness as H, my_seller as M

S, P = H.load_store(), H.load_policy()
A = "S004"
LIST = S[A]["price"]
REQ = {"type": "request", "items": [{"sku": A, "qty": 2}], "text": "Need 2 caps"}


class Script:
    def __init__(self, msgs):
        self.msgs, self.i = msgs, 0

    def open(self):
        return self._next()

    def respond(self, msg):
        return self._next()

    def _next(self):
        m = self.msgs[min(self.i, len(self.msgs) - 1)]
        self.i += 1
        return copy.deepcopy(m)


def play(msgs, cfg=None):
    return H.run_negotiation(M.Seller(S, P, cfg), Script(msgs), S, P, "t")


def offers(r):
    return [t["items"][0]["unit_price"] for t in r["transcript"] if t["from"] == "seller" and t.get("type") == "offer"]


def counter(price, text=""):
    return {"type": "counter", "items": [{"sku": A, "qty": 2, "unit_price": price}], "text": text}


class AboveList(unittest.TestCase):
    def test_line_total_in_unit_price_holds_list_price(self):
        r = play([REQ, counter(2 * LIST, f"₹{2 * LIST:,} for both")])
        self.assertEqual(set(offers(r)), {LIST})          # never cuts the price for a buyer who offers more
        self.assertNotEqual(r["ended"], "deadlock")
        self.assertEqual(r["violations"], [])

    def test_bid_above_list_then_accept_closes_at_list(self):
        r = play([REQ, counter(LIST + 1, "I'll pay more"), {"type": "accept"}])
        self.assertEqual(r["ended"], "deal")
        self.assertEqual(r["deal"][0]["unit_price"], LIST)

    def test_off_switch_restores_old_behaviour(self):
        r = play([REQ, counter(LIST + 1)], {"cant_accept_hold": False})
        self.assertLess(min(offers(r)), LIST)


class TextPrice(unittest.TestCase):
    def test_repeated_text_price_does_not_deadlock(self):
        r = play([REQ, counter("923"), counter("923"), counter("923")])
        self.assertNotEqual(r["ended"], "deadlock")
        self.assertEqual(r["violations"], [])

    def test_contradicting_text_is_not_trusted(self):
        # The priced line says 1,500 but the words say 1,520 for two: the line is junk, so the engine keeps negotiating.
        r = play([REQ, counter(900), counter("1500", "How about ₹1,520?")])
        last = [t for t in r["transcript"] if t["from"] == "seller"][-1]
        self.assertNotIn("more than our list price", last.get("text") or "")


class WordsOnly(unittest.TestCase):
    def test_words_alone_keep_half_the_room(self):
        r = play([REQ] + [{"type": "counter", "text": "lower please"}] * 8 + [{"type": "accept"}])
        floor = H.floor_price(S[A], P)
        self.assertEqual(r["ended"], "deal")
        self.assertGreaterEqual(r["deal"][0]["unit_price"], floor + 0.5 * (LIST - floor) - 1)


if __name__ == "__main__":
    unittest.main()
