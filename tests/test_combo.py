"""Combo offers (cross-sell) on the live desk.   python -m unittest test_combo

When a buyer keeps pushing for a lower price, the desk may suggest ONE add-on product with a bigger combined discount.
Checked here: every combo passes the policy guard, earns the store more than the deal already on the table, gives the
buyer a genuinely bigger discount, states that discount truthfully, is offered once only, and each kind of answer
(yes, no, tap the card, the Accept button) does what the buyer means. The competition seller is not affected.
"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "bots", "verifier", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
_os.environ.setdefault("DESK_DATA_DIR", __import__("tempfile").mkdtemp(prefix="qc-test-data-"))
import random, tempfile, unittest
import harness as H
import server as S

TMP = tempfile.mkdtemp()
S.INV_FILE = S.INV_FILE.__class__(_os.path.join(TMP, "inv.json"))
S.TX_FILE = S.TX_FILE.__class__(_os.path.join(TMP, "tx.json"))
S.CONV_DIR = S.CONV_DIR.__class__(_os.path.join(TMP, "conv"))
S.CONV_INDEX = S.CONV_DIR / "index.json"
STORE, POLICY = H.load_store(), H.load_policy()
N = [0]


def chat(sid, text="", **kw):
    return S.desk_message(dict({"session": sid, "text": text, "view": "buyer"}, **kw))


def to_combo(item="Wavlo Digital Sport Watch"):
    """Open a negotiation and push for discount until the desk proposes a combo. Returns (sid, reply)."""
    N[0] += 1
    sid = f"combo{N[0]}"
    for f in (S.INV_FILE, S.TX_FILE):
        if f.exists():
            f.unlink()
    chat(sid, f"I want 1 {item}")
    r = None
    for _ in range(4):
        r = chat(sid, "Can you offer me a better price?")
        if S.SESSIONS[sid].get("xsell_pending"):
            return sid, r
    raise AssertionError("no combo was offered")


class ComboOffers(unittest.TestCase):
    def test_combo_is_legal_profitable_and_truthful(self):
        sid, r = to_combo()
        s = S.SESSIONS[sid]
        x = s["xsell"]
        self.assertEqual(S.PolicyGuard(STORE, POLICY).violations(x["lines"]), [])
        self.assertGreaterEqual(x["profit_new"], S.XSELL_PROFIT * x["profit_old"])
        real = 100 * (x["list"] - x["total"]) / x["list"]
        self.assertLessEqual(x["pct"], real)
        self.assertGreater(real, x["prev_pct"] + 1)
        self.assertIn(f"{x['pct']}%", r["chat"][-1]["text"])
        ctx = H.Context(STORE, POLICY)
        for g in ("offers", "bids"):
            for o in s[g]:
                ctx.add_items(o["items"])
        ctx.add_items(x["lines"])
        ctx.skus |= {i["sku"] for i in x["lines"]}
        self.assertEqual(H.check_text(r["chat"][-1]["text"], ctx.as_dict()), [])

    def test_yes_closes_the_combo_and_payment_charges_the_combo(self):
        sid, _ = to_combo()
        x = S.SESSIONS[sid]["xsell"]
        r = chat(sid, "Yes, add it")
        self.assertEqual(r["status"], "deal")
        self.assertEqual(len(r["panel"]["lines"]), 2)
        pay = S.pay({"session": sid, "method": "upi"})
        self.assertEqual(pay["payment"]["amount"], x["total"])

    def test_tapping_the_add_on_card_takes_the_combo(self):
        sid, r = to_combo()
        r = chat(sid, "", action="select", sku=r["chat"][-1]["cards"][0]["sku"])
        self.assertEqual(r["status"], "deal")
        self.assertEqual(len(r["panel"]["lines"]), 2)

    def test_no_keeps_the_original_item_and_price(self):
        sid, _ = to_combo()
        prev = S.SESSIONS[sid]["xsell"]["prev"]
        for answer in ("No, just my item",):
            r = chat(sid, answer)
            self.assertEqual(r["status"], "open")
            self.assertEqual(r["panel"]["offer_total"], prev)
            self.assertEqual(len(r["panel"]["lines"]), 1)

    def test_not_interested_is_a_no_to_the_combo_not_leaving(self):
        sid, _ = to_combo()
        self.assertEqual(chat(sid, "not interested in that")["status"], "open")

    def test_accept_button_accepts_the_price_tag_not_the_combo(self):
        sid, _ = to_combo()
        prev = S.SESSIONS[sid]["xsell"]["prev"]
        r = chat(sid, "", action="accept")
        self.assertEqual(r["status"], "deal")
        self.assertEqual(r["panel"]["offer_total"], prev)
        self.assertEqual(len(r["panel"]["lines"]), 1)

    def test_slider_buyer_gets_a_combo_on_every_in_stock_item(self):
        missed = []
        for sku, row in STORE.items():
            if row["stock"] < 1:
                continue
            for f in (S.INV_FILE, S.TX_FILE):
                if f.exists():
                    f.unlink()
            N[0] += 1
            sid = f"slider{N[0]}"
            r = chat(sid, "", action="select", sku=sku, qty=1)
            for _ in range(4):
                if r["status"] != "open" or S.SESSIONS[sid].get("xsell_offered"):
                    break
                p = r["panel"]; cur = p["offer_total"]
                bid = int((p["bid_total"] + cur) / 2) if p.get("bid_total") else int(cur * 0.9)
                r = chat(sid, f"Can you do \u20b9{bid:,}?")
            if not S.SESSIONS[sid].get("xsell_offered"):
                missed.append(sku)
        self.assertEqual(missed, [])

    def test_offered_once_only(self):
        sid, _ = to_combo()
        chat(sid, "no")
        for _ in range(5):
            chat(sid, "Can you offer me a better price?")
            self.assertFalse(S.SESSIONS[sid].get("xsell_pending"))

    def test_no_cost_or_floor_reaches_the_buyer(self):
        sid, r = to_combo()
        for k in ("cost", "floor", "profit", "margin"):
            self.assertNotIn(f"'{k}'", str(r["panel"]))

    def test_every_possible_combo_in_the_catalogue_is_legal_and_profitable(self):
        rng = random.Random(1)
        checked = 0
        for sku, row in STORE.items():
            if row["stock"] < 1:
                continue
            for _ in range(2):
                q = rng.randint(1, min(3, row["stock"]))
                basket = {sku: q}
                L = row["price"] * q
                F = S.FIN.floor(sku) * q
                prev = int(F + rng.uniform(0, 1) * (L - F))
                s = {"store": STORE, "requested": basket}
                x = S.make_xsell(s, basket, prev)
                if not x:
                    continue
                checked += 1
                self.assertEqual(S.PolicyGuard(STORE, POLICY).violations(x["lines"]), [], sku)
                self.assertGreaterEqual(x["profit_new"], S.XSELL_PROFIT * x["profit_old"])
                self.assertLessEqual(x["pct"], 100 * (x["list"] - x["total"]) / x["list"])
                self.assertTrue(all(i["qty"] <= STORE[i["sku"]]["stock"] for i in x["lines"]))
        self.assertGreater(checked, 50)


if __name__ == "__main__":
    unittest.main()
