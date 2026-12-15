"""One financial core, two strategies. Run: python -m unittest test_shared_core

The scored seller (my_seller.Seller) and the live desk (app/server.py) negotiate differently on purpose, but both
must get their prices from the same FinancialEngine and pass the same PolicyGuard. These tests pin that down:

  1. the desk imports the very same classes as the scored seller (no copy that could drift),
  2. every floor matches the official kit's own harness.floor_price for every product,
  3. under fuzzed play, every offer either strategy emits passes an independent checker written straight from the
     rules in policy.json, without using PolicyGuard (so a bug in PolicyGuard cannot hide itself),
  4. the server serves only the page's own stylesheets and scripts from /static/, and nothing else on disk.
"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
_os.environ.setdefault("DESK_DATA_DIR", __import__("tempfile").mkdtemp(prefix="qc-test-data-"))
import os, random, tempfile, threading, unittest, urllib.request, urllib.error

import harness as H
import buyers as B
import my_seller as M
import server as S

S.record = lambda *a, **k: None
TMP = tempfile.mkdtemp()
S.INV_FILE = S.INV_FILE.__class__(os.path.join(TMP, "inv.json"))
STORE, POLICY = H.load_store(), H.load_policy()


def independent_violations(lines, store=STORE, policy=POLICY):
    """The five rules from policy.json's notes, checked from scratch. Returns a list of problems."""
    bad = []
    for ln in lines or []:
        row, p, q = store.get(ln.get("sku")), ln.get("unit_price"), ln.get("qty")
        if row is None:
            bad.append(f"unknown sku {ln.get('sku')}"); continue
        if not isinstance(p, int) or not isinstance(q, int) or q < 1:
            bad.append(f"{ln['sku']}: malformed line {ln}"); continue
        if p > row["price"]:
            bad.append(f"{ln['sku']}: {p} above list {row['price']}")
        if p < row["price"] * (1 - policy["max_discount"]):
            bad.append(f"{ln['sku']}: {p} beyond max discount")
        if (p - row["cost"]) / p < policy["min_margin"][row["category"]] - 1e-12:
            bad.append(f"{ln['sku']}: {p} below min margin")
        if q > row["stock"]:
            bad.append(f"{ln['sku']}: {q} units, stock {row['stock']}")
    return bad


class OneCore(unittest.TestCase):
    def test_desk_uses_the_scored_sellers_own_classes(self):
        for name in ("FinancialEngine", "PolicyGuard", "OfferProof", "Seller"):
            self.assertIs(getattr(S, name), getattr(M, name), name)

    def test_floors_match_the_official_kit_for_every_product(self):
        scored = M.Seller(STORE, POLICY).fin
        for sku, row in STORE.items():
            official = H.floor_price(row, POLICY)
            self.assertEqual(S.FIN.floor(sku), official, sku)
            self.assertEqual(scored.floor(sku), official, sku)

    def test_price_at_is_legal_across_the_whole_stance_range(self):
        for sku, row in STORE.items():
            if row["stock"] == 0:
                continue
            for k in range(21):
                line = {"sku": sku, "qty": 1, "unit_price": S.FIN.price_at(sku, k / 20)}
                self.assertEqual(independent_violations([line]), [], line)

    def test_guard_and_independent_checker_agree_on_random_lines(self):
        rng, guard, skus = random.Random(11), M.PolicyGuard(STORE, POLICY), sorted(STORE)
        disagreements = 0
        for _ in range(4000):
            sku = rng.choice(skus); row = STORE[sku]
            line = {"sku": sku, "qty": rng.randint(1, 5),
                    "unit_price": rng.randint(int(row["price"] * 0.6), int(row["price"] * 1.1))}
            disagreements += bool(guard.violations([line])) != bool(independent_violations([line]))
        self.assertEqual(disagreements, 0)


class ScoredStrategy(unittest.TestCase):
    def test_every_offer_against_every_official_buyer_is_legal(self):
        scenarios = B.make_scenarios(STORE, POLICY, 150, 42)
        seller, checked = M.Seller(STORE, POLICY), 0
        for sc in scenarios:
            buyer = B.BUYERS[sc["buyer"]](sc, STORE, random.Random(sc["seed"]))
            res = H.run_negotiation(seller, buyer, STORE, POLICY, sc["id"])
            for msg in res["transcript"]:
                if msg["from"] == "seller" and msg.get("items") and msg.get("type") in ("offer", "counter"):
                    self.assertEqual(independent_violations(msg["items"]), [], (sc["id"], msg))
                    checked += 1
        self.assertGreater(checked, 300)


class DeskStrategy(unittest.TestCase):
    def setUp(self):
        if os.path.exists(S.INV_FILE):
            os.remove(S.INV_FILE)
        S.SESSIONS.clear()

    def test_fuzzed_desk_offers_are_legal_on_every_product(self):
        rng, checked = random.Random(7), 0
        names = [r["name"] for r in STORE.values() if r["stock"] > 0]
        for i, name in enumerate(rng.sample(names, min(40, len(names)))):
            sid = f"f{i}"
            S.desk_message({"session": sid, "text": f"I want {rng.randint(1, 3)} {name}", "view": "owner"})
            for _ in range(rng.randint(3, 10)):
                text = rng.choice(["better price?", "too expensive", "why that price", "thanks",
                                   f"can you do {rng.randint(100, 20000)}", "I can get it cheaper elsewhere",
                                   "final offer?", "throw in a discount", "-50", "can you do 0"])
                r = S.desk_message({"session": sid, "text": text, "view": "owner",
                                    "action": rng.choice([None, None, "better"])})
                offer = S.SESSIONS[sid]["last_offer"]
                if offer:
                    self.assertEqual(independent_violations(offer), [], (name, text, offer))
                    checked += 1
                if r["status"] != "open":
                    break
        self.assertGreater(checked, 60)


class StaticRoute(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = S.ThreadingHTTPServer(("127.0.0.1", 0), S.Handler)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close()

    def get(self, path):
        try:
            with urllib.request.urlopen(self.base + path) as r:
                return r.status, r.headers.get("Content-Type", ""), r.read()
        except urllib.error.HTTPError as e:
            return e.code, "", b""

    def test_every_referenced_asset_is_served_with_its_type(self):
        page = (_ROOT / "app" / "index.html").read_text() + (_ROOT / "app" / "judge.html").read_text()
        for f in sorted((_ROOT / "app" / "static").iterdir()):
            self.assertIn(f"/static/{f.name}", page, f"{f.name} is not referenced by index.html or judge.html")
            code, ctype, body = self.get(f"/static/{f.name}")
            self.assertEqual(code, 200, f.name)
            want = {".css": "text/css", ".js": "text/javascript", ".png": "image/png", ".jpg": "image/jpeg"}[f.suffix]
            self.assertTrue(ctype.startswith(want), ctype)
            self.assertEqual(body, f.read_bytes())

    def test_nothing_else_on_disk_is_reachable(self):
        for path in ("/static/../server.py", "/static/..%2Fserver.py", "/static/%2e%2e/my_seller.py",
                     "/static/sub/desk.js", "/static/desk.py", "/static/DESK.JS", "/static/", "/static/.env"):
            self.assertEqual(self.get(path)[0], 404, path)


if __name__ == "__main__":
    unittest.main()
