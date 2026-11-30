"""Reference POS / e-commerce connector (app/pos_connector.py), offline: sample exports with the platforms' own column
names, and a local HTTP server standing in for the store's order endpoint.   python -m unittest test_pos_connector"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.environ.setdefault("DESK_DATA_DIR", __import__("tempfile").mkdtemp(prefix="qc-test-data-"))
import csv, json, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import harness as H
import pos_connector as PC

POLICY = H.load_policy()

SHOPIFY = """Handle,Title,Vendor,Type,Option1 Name,Option1 Value,Variant SKU,Variant Price,Cost per item,Variant Inventory Qty
trail-shoe,Trail Runner,Stridex,Shoes,Size,UK 8,TR-8,"3,499.00",1500.00,4
trail-shoe,,,,Size,UK 9,TR-9,3499.00,1500.00,0
canvas-tote,Canvas Tote,Baggo,Bags,Title,Default Title,CT-1,999.00,,7
desk-lamp,Desk Lamp,Lumo,Home Decor,Title,Default Title,DL-1,1299.00,600.00,3
cheap-cap,Logo Cap,Hatto,Caps,Title,Default Title,CP-1,500.00,450.00,9
trail-shoe-dup,Trail Runner Copy,Stridex,Shoes,Title,Default Title,TR-8,3499.00,1500.00,1
"""

WOO = """ID,Type,SKU,Name,Published,Regular price,Sale price,Stock,Categories,Brands
11,simple,EB-1,Pulse Earbuds,1,2499,,12,"Electronics > Audio",Sonix
12,simple,WT-1,Field Watch,1,₹5999,,2,Watches,Tikr
13,simple,SH-1,Oxford Shirt,1,1499,,5,"Clothing > Shirts, Sale",Loomsy
"""
COSTS = "sku,cost\nEB-1,1100\nWT-1,2600\n"


def _write(d, name, text):
    p = _os.path.join(d, name)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    return p


class CatalogueImport(unittest.TestCase):
    def test_shopify_export(self):
        with tempfile.TemporaryDirectory() as d:
            rows, issues = PC.import_catalogue(_write(d, "s.csv", SHOPIFY), policy=POLICY)
        got = {r["sku"]: r for r in rows}
        self.assertEqual(set(got), {"TR-8", "TR-9", "CP-1"})
        self.assertEqual(got["TR-8"], {"sku": "TR-8", "name": "Trail Runner, UK 8", "category": "footwear", "brand": "Stridex",
                                       "price": 3499, "cost": 1500, "stock": 4})
        self.assertEqual(got["TR-9"]["name"], "Trail Runner, UK 9")
        why = {x["sku"]: x["reason"] for x in issues if x["level"] == "skipped"}
        self.assertIn("no cost", why["CT-1"])
        self.assertIn("does not map to a policy category", why["DL-1"])
        self.assertIn("duplicate SKU", why["TR-8"])
        warn = [x for x in issues if x["level"] == "warning" and x["sku"] == "CP-1"]
        self.assertTrue(warn and "can never be sold" in warn[0]["reason"])

    def test_woocommerce_export_with_cost_file(self):
        with tempfile.TemporaryDirectory() as d:
            rows, issues = PC.import_catalogue(_write(d, "w.csv", WOO), policy=POLICY, cost_file=_write(d, "c.csv", COSTS))
        got = {r["sku"]: r for r in rows}
        self.assertEqual(got["EB-1"]["category"], "electronics")
        self.assertEqual((got["WT-1"]["price"], got["WT-1"]["cost"], got["WT-1"]["category"]), (5999, 2600, "watches"))
        self.assertNotIn("SH-1", got)
        self.assertTrue(any(x["sku"] == "SH-1" and "no cost" in x["reason"] for x in issues))

    def test_category_map_and_output_loads_in_the_official_harness(self):
        with tempfile.TemporaryDirectory() as d:
            rows, _ = PC.import_catalogue(_write(d, "s.csv", SHOPIFY), policy=POLICY, category_map={"Home Decor": "accessories"})
            self.assertIn("DL-1", {r["sku"] for r in rows})
            out = _os.path.join(d, "store.csv")
            PC.write_store_csv(rows, out)
            store = H.load_store(out)
            self.assertEqual(store["DL-1"]["category"], "accessories")
            self.assertEqual(store["TR-8"]["price"], 3499)

    def test_unknown_export_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                PC.import_catalogue(_write(d, "x.csv", "a,b\n1,2\n"), policy=POLICY)

    def test_cli_does_not_touch_store_csv_when_nothing_imports(self):
        with tempfile.TemporaryDirectory() as d:
            out = _write(d, "store.csv", "keep me\n")
            bad = _write(d, "b.csv", "sku,name,category,brand,price,cost,stock\nX,,apparel,,100,50,1\n")
            self.assertEqual(PC.main(["import", bad, "--out", out]), 1)
            self.assertEqual(open(out).read(), "keep me\n")


class Endpoint(BaseHTTPRequestHandler):
    answers, received = [], []

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        Endpoint.received.append(({k.lower(): v for k, v in self.headers.items()}, body))
        code = Endpoint.answers.pop(0) if Endpoint.answers else 200
        self.send_response(code)
        self.end_headers()

    def log_message(self, *a):
        pass


class OrderHandOff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), Endpoint)
        cls.url = f"http://127.0.0.1:{cls.srv.server_address[1]}/orders"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.store = H.load_store()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close()

    def setUp(self):
        Endpoint.answers, Endpoint.received = [], []
        sku = next(iter(self.store))
        self.lines = [{"sku": sku, "qty": 1, "unit_price": self.store[sku]["price"] - 100}]

    def test_order_is_stable_and_totals_add_up(self):
        a = PC.order_from_deal("s1", self.lines, self.store)
        b = PC.order_from_deal("s1", list(self.lines), self.store)
        self.assertEqual(a["order_id"], b["order_id"])
        self.assertNotEqual(a["order_id"], PC.order_from_deal("s2", self.lines, self.store)["order_id"])
        self.assertEqual(a["total"], sum(l["qty"] * l["unit_price"] for l in self.lines))
        self.assertNotIn("cost", json.dumps(a))

    def test_retry_then_deliver_signed_and_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            box = PC.OrderOutbox(d, self.url, "s3cret")
            order = PC.order_from_deal("s1", self.lines, self.store)
            self.assertTrue(box.enqueue(order))
            self.assertFalse(box.enqueue(order))
            Endpoint.answers = [500]
            self.assertEqual(box.flush(), {"sent": 0, "kept": 1, "failed": 0})
            self.assertEqual(box.flush(), {"sent": 1, "kept": 0, "failed": 0})
            headers, body = Endpoint.received[-1]
            self.assertTrue(PC.verify_signature("s3cret", body, headers["x-quidcraft-signature"]))
            self.assertFalse(PC.verify_signature("wrong", body, headers["x-quidcraft-signature"]))
            self.assertEqual(headers["idempotency-key"], order["order_id"])
            self.assertEqual(json.loads(body)["lines"][0]["unit_price"], self.lines[0]["unit_price"])
            self.assertFalse(box.enqueue(order))
            self.assertEqual(box.flush(), {"sent": 0, "kept": 0, "failed": 0})

    def test_rejected_order_is_parked_with_the_reason(self):
        with tempfile.TemporaryDirectory() as d:
            box = PC.OrderOutbox(d, self.url, "s3cret")
            box.enqueue(PC.order_from_deal("s9", self.lines, self.store))
            Endpoint.answers = [400]
            self.assertEqual(box.flush(), {"sent": 0, "kept": 0, "failed": 1})
            self.assertIn("HTTP 400", next(_Path(d, "failed").glob("*.reason.txt")).read_text())

    def test_unreachable_store_keeps_the_order(self):
        with tempfile.TemporaryDirectory() as d:
            box = PC.OrderOutbox(d, "http://127.0.0.1:9/orders", "s3cret", timeout=2)
            box.enqueue(PC.order_from_deal("s5", self.lines, self.store))
            self.assertEqual(box.flush(), {"sent": 0, "kept": 1, "failed": 0})
            self.assertEqual(len(box.pending()), 1)

    def test_desk_hands_off_only_when_configured(self):
        with tempfile.TemporaryDirectory() as d:
            _os.environ.pop("POS_WEBHOOK_URL", None)
            self.assertIsNone(PC.hand_off("s7", self.lines, self.store, outbox_dir=d))
            _os.environ["POS_WEBHOOK_URL"] = self.url
            try:
                self.assertEqual(PC.hand_off("s7", self.lines, self.store, outbox_dir=d)["sent"], 1)
            finally:
                _os.environ.pop("POS_WEBHOOK_URL", None)

    def test_desk_hands_a_closed_deal_to_the_pos(self):
        import server as S
        with tempfile.TemporaryDirectory() as d:
            _os.environ.update(POS_WEBHOOK_URL=self.url, POS_WEBHOOK_SECRET="s3cret", POS_OUTBOX_DIR=_os.path.join(d, "box"))
            try:
                S.hand_off_deal("desk1", self.lines).join(10)
            finally:
                for k in ("POS_WEBHOOK_URL", "POS_WEBHOOK_SECRET", "POS_OUTBOX_DIR"):
                    _os.environ.pop(k, None)
            headers, body = Endpoint.received[-1]
            self.assertTrue(PC.verify_signature("s3cret", body, headers["x-quidcraft-signature"]))
            self.assertEqual(json.loads(body)["session"], "desk1")
            self.assertEqual(len(list(_Path(d, "box", "sent").glob("*.json"))), 1)


if __name__ == "__main__":
    unittest.main()
