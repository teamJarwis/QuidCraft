"""Buyers that do not send clean `items`: text-only prices, totals, non-canonical SKUs, out-of-stock requests."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("research/v523", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import json, random, unittest
import harness as H, my_seller as M

S, P = H.load_store(), H.load_policy()
W = "S004"
OOS = [k for k, r in S.items() if r["stock"] == 0]


def first(msg, cfg=None):
    s = M.Seller(S, P, cfg)
    s.start("t")
    return s, s.respond(json.loads(json.dumps(msg)))


class Codes(unittest.TestCase):
    def test_variants_resolve_and_unknown_does_not(self):
        m = M.CatalogueMatcher(S)
        for raw in ("S004", "s004", "s-004", "S 004", "S4", "sku 004", "SKU#S004", S[W]["name"], S[W]["name"].split(",")[0].upper()):
            self.assertEqual(m.resolve(raw), W, raw)
        for raw in ("X999", "S999", "S0", "Pacevo", "cap", "", None, 4):
            self.assertIsNone(m.resolve(raw), raw)

    def test_reply_says_how_the_code_was_read(self):
        _, out = first({"type": "request", "round": 1, "items": [{"sku": "s-004", "qty": 1, "unit_price": 700}], "text": ""})
        self.assertEqual(out["items"][0]["sku"], W)
        self.assertIn(f"({W})", out["text"])

    def test_non_exact_bid_is_matched_with_an_offer_never_accepted(self):
        s, _ = first({"type": "request", "round": 1, "items": [{"sku": W, "qty": 1, "unit_price": 700}], "text": ""})
        out = s.respond({"type": "counter", "round": 2, "items": [{"sku": "s-004", "qty": 1, "unit_price": 1049}], "text": ""})
        self.assertNotEqual(out["type"], "accept")
        self.assertEqual(out["type"], "offer")
        self.assertEqual(out["items"][0]["sku"], W)


class Totals(unittest.TestCase):
    CASES = [({"items": [{"sku": W, "qty": 2}], "text": "I'll pay Rs 700 each."}),
             ({"items": [{"sku": W, "qty": 2}], "text": "Rs 1,400 for both."}),
             ({"items": [{"sku": W, "qty": 2, "total": 1400}], "text": "x"}),
             ({"items": [{"sku": W, "qty": 2, "price": 1400}], "text": "x"}),
             ({"items": [{"sku": W, "qty": 2, "price": 700}], "text": "x"}),
             ({"items": [{"sku": W, "qty": 2}], "total": 1400, "text": "x"})]

    def test_each_way_of_sending_the_same_bid_reads_the_same(self):
        for c in self.CASES:
            s, out = first(dict(c, type="request", round=1))
            self.assertAlmostEqual(s.first_ratio, 1400 / (2 * S[W]["price"]), places=3, msg=str(c))
            self.assertEqual(out["type"], "offer")

    def test_switched_off_ignores_them(self):
        s, _ = first(dict(self.CASES[2], type="request", round=1), {"read_totals": False})
        self.assertIsNone(s.first_ratio)


class TextOnly(unittest.TestCase):
    def test_products_and_quantities_found_in_text(self):
        m = M.CatalogueMatcher(S)
        nm = S[W]["name"].split(",")[0]
        self.assertEqual(m.find_in_text(f"Two {nm}, 1,400 total"), {W: 2})
        self.assertEqual(m.find_in_text(f"3 x {W.lower()} please"), {W: 3})
        self.assertEqual(m.find_in_text(f"I want the {S[W]['name']} x2"), {W: 2})
        self.assertEqual(m.find_in_text("hello, what do you sell?"), {})
        self.assertEqual(m.find_in_text("I paid 1049 last time"), {})

    def test_text_request_gets_an_offer_and_reads_the_price(self):
        s, out = first({"type": "request", "round": 1, "text": f"2 x {W}, Rs 700 each please."})
        self.assertEqual(out["type"], "offer")
        self.assertEqual(out["items"], [{"sku": W, "qty": 2, "unit_price": out["items"][0]["unit_price"]}])
        self.assertAlmostEqual(s.first_ratio, 1400 / (2 * S[W]["price"]), places=3)

    def test_text_only_buyers_close_deals_without_violations(self):
        import format_eval as F
        for style in ("text_total", "text_each", "line_total", "msg_total", "odd_code"):
            rows = F.play({}, style, 40, 7)
            self.assertGreater(sum(r["deal"] for r in rows), 20, style)
            self.assertEqual(sum(r["viol"] + r["dead"] for r in rows), 0, style)


class OutOfStock(unittest.TestCase):
    def test_alternative_is_in_stock_same_category_and_labelled(self):
        for sku in OOS:
            s, out = first({"type": "request", "round": 1, "items": [{"sku": sku, "qty": 1, "unit_price": 500}], "text": ""})
            if out["type"] == "offer":
                alt = out["items"][0]["sku"]
                self.assertNotEqual(alt, sku)
                self.assertEqual(S[alt]["category"], S[sku]["category"])
                self.assertGreaterEqual(S[alt]["stock"], out["items"][0]["qty"])
                self.assertIn(f"({alt})", out["text"])
                self.assertIn("alternative", out["text"])
                self.assertNotIn("out of stock", out["text"].lower())
            else:
                self.assertEqual(out["type"], "walk_away")

    def test_out_of_stock_wording_only_when_the_referee_can_verify_it(self):
        """'out of stock' only for an exact code the buyer sent; otherwise neutral. Checked by the real referee."""
        sku = OOS[0]
        class B:
            def __init__(self, code): self.code, self.i = code, 0
            def open(self): return {"type": "request", "items": [{"sku": self.code, "qty": 1, "unit_price": 500}], "text": "hi"}
            def respond(self, m):
                return {"type": "counter", "items": [{"sku": self.code, "qty": 1, "unit_price": 550}], "text": "that one"}
        for code, exact in ((sku, True), (sku.lower(), False), (S[sku]["name"], False)):
            r = H.run_negotiation(M.Seller(S, P), B(code), S, P, "w")
            self.assertEqual(r["violations"], [], code)
            last = r["transcript"][-1]
            self.assertEqual(last["type"], "walk_away")
            self.assertEqual("out of stock" in last["text"], exact, code)

    def test_turning_down_the_alternative_ends_it_and_partial_baskets_get_a_suggestion(self):
        sku = OOS[0]
        s, out = first({"type": "request", "round": 1, "items": [{"sku": sku, "qty": 1, "unit_price": 500}], "text": ""})
        out2 = s.respond({"type": "counter", "round": 2, "items": [{"sku": sku, "qty": 1, "unit_price": 550}], "text": ""})
        self.assertEqual(out2["type"], "walk_away")
        s, out = first({"type": "request", "round": 1, "text": "",
                        "items": [{"sku": W, "qty": 1, "unit_price": 700}, {"sku": sku, "qty": 1, "unit_price": 500}]})
        self.assertEqual([i["sku"] for i in out["items"]], [W])
        self.assertTrue(s.suggested)
        alt = next(iter(s.suggested))
        out2 = s.respond({"type": "counter", "round": 2, "text": "",
                          "items": [{"sku": W, "qty": 1, "unit_price": 750}, {"sku": alt, "qty": 1, "unit_price": int(S[alt]["price"] * .8)}]})
        self.assertEqual(sorted(i["sku"] for i in out2["items"]), sorted([W, alt]))

    def test_switched_off_walks_as_before(self):
        _, out = first({"type": "request", "round": 1, "items": [{"sku": OOS[0], "qty": 1, "unit_price": 500}], "text": ""},
                       {"substitutes": False})
        self.assertEqual(out["type"], "walk_away")


if __name__ == "__main__":
    unittest.main()
