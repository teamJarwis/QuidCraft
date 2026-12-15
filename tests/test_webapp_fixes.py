"""Web-app fixes found in the full walkthrough (v6.6): the page waits for the shop's data before drawing, the microphone is
not offered where browsers block it, the voice launcher keeps clear of the page's controls, a buyer who loses the last
unit to another buyer is told so plainly with similar items, and buyer messages carry the round the seller answered in."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", "verifier", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
_os.environ.setdefault("DESK_DATA_DIR", __import__("tempfile").mkdtemp(prefix="qc-test-data-"))
import copy, unittest
import server as S

S.record = lambda *a, **k: None
DESK_JS = (_ROOT / "app" / "static" / "desk.js").read_text(encoding="utf-8")
JARVIS_CSS = (_ROOT / "app" / "static" / "jarvis.css").read_text(encoding="utf-8")


class PageFixes(unittest.TestCase):
    def test_route_waits_for_the_shop_data(self):
        body = DESK_JS[DESK_JS.index("function route(){"):][:200]
        self.assertIn("if(!S) return;", body)

    def test_microphone_hidden_on_insecure_pages(self):
        self.assertIn("window.isSecureContext===false", DESK_JS)
        i = DESK_JS.index("window.isSecureContext===false")
        self.assertIn("mic.hidden=true", DESK_JS[i:i + 200])

    def test_voice_launcher_keeps_clear_on_small_screens(self):
        self.assertIn("@media (max-width:760px)", JARVIS_CSS)
        self.assertIn('body[data-page="negotiate"] #view{padding-bottom', JARVIS_CSS)


class SoldOut(unittest.TestCase):
    def setUp(self):
        self.store = copy.deepcopy(S.live_store())
        self.sku = next(k for k, v in self.store.items() if v["stock"] > 0)

    def test_last_unit_gone_names_item_and_alternatives(self):
        self.store[self.sku]["stock"] = 0
        text = S.sold_out_text(self.store, [{"sku": self.sku, "qty": 1, "unit_price": 1}])
        self.assertIn("another buyer has just bought the last " + self.store[self.sku]["name"], text)
        self.assertIn("Similar items in stock", text)
        self.assertNotIn("policy", text)

    def test_some_left_says_how_many(self):
        self.store[self.sku]["stock"] = 1
        text = S.sold_out_text(self.store, [{"sku": self.sku, "qty": 3, "unit_price": 1}])
        self.assertIn("only 1 is left", text)


class RoundLabels(unittest.TestCase):
    def test_buyer_message_carries_the_round_the_seller_answered_in(self):
        sid = None
        for t in ["I want the Pacevo Drift running shoes in white", "₹1,600", "I want 2 instead", "₹3,500"]:
            r = S.safe_desk_message({"session": sid, "text": t, "view": "owner"})
            sid = r["session"]
            buyer, seller = r["chat"][-2], r["chat"][-1]
            self.assertEqual(buyer["role"], "buyer")
            self.assertEqual(buyer["round"], seller["round"], t)


if __name__ == "__main__":
    unittest.main()
