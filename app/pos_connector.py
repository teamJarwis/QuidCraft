"""Reference connector between QuidCraft and a store's POS or e-commerce platform. Standard library only.

Two jobs, both tested offline (tests/test_pos_connector.py); NOT yet run against a live store account:

1. Catalogue import.  A product export from Shopify (product CSV: Handle, Title, Vendor, Type, Variant SKU,
   Variant Price, Cost per item, Variant Inventory Qty), WooCommerce (built-in export: SKU, Name, Regular price,
   Stock, Categories; costs from a cost-of-goods column or a separate cost file) or a generic CSV becomes store.csv.
   It never guesses what decides a price floor: a product without a cost, a valid price, a SKU, or a category that
   maps to one of policy.json's categories is left out and listed with the reason.
       python app/pos_connector.py import products_export.csv --out store.csv [--format shopify|woocommerce|generic]
              [--category-map map.json] [--cost-file costs.csv]

2. Order hand-off.  A closed deal becomes an order (lines, unit prices, total, currency) with an idempotency key, is
   written to a durable outbox first, and is then POSTed to the store's endpoint with an HMAC-SHA256 signature.
   A network failure or a 5xx keeps the order for the next flush; a 4xx moves it to outbox/failed with the reason.
   The receiver checks the signature with verify_signature() and ignores a repeated Idempotency-Key.
       set POS_WEBHOOK_URL=https://pos.example/orders   set POS_WEBHOOK_SECRET=...   (the desk then hands off deals)
       python app/pos_connector.py flush --outbox data/outbox                          (retry anything pending)
"""
import argparse
import csv
import hashlib
import hmac
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
FIELDS = ["sku", "name", "category", "brand", "price", "cost", "stock"]

# column names as the platforms export them (matched case-insensitively); first match wins
COLUMNS = {
    "shopify": {"sku": ["Variant SKU"], "name": ["Title"], "brand": ["Vendor"], "category": ["Type", "Product Category"],
                "price": ["Variant Price"], "cost": ["Cost per item"], "stock": ["Variant Inventory Qty"],
                "handle": ["Handle"], "option": ["Option1 Value"]},
    "woocommerce": {"sku": ["SKU"], "name": ["Name"], "brand": ["Brands", "Brand"], "category": ["Categories"],
                    "price": ["Regular price"], "cost": ["Meta: _wc_cog_cost", "Cost", "Cost price"], "stock": ["Stock"]},
    "generic": {k: [k] for k in FIELDS},
}

# platform category text -> policy category, by keyword; override or extend with --category-map
DEFAULT_CATEGORY_MAP = {
    "footwear": ["shoe", "sneaker", "footwear", "sandal", "boot", "slipper", "loafer"],
    "apparel": ["shirt", "t-shirt", "tee", "apparel", "clothing", "jeans", "trouser", "dress", "jacket", "hoodie", "kurta"],
    "electronics": ["electronic", "earbud", "headphone", "speaker", "charger", "power bank", "cable", "phone"],
    "accessories": ["accessor", "wallet", "belt", "cap", "hat", "sunglass", "scarf"],
    "bags": ["bag", "backpack", "tote", "luggage", "sling"],
    "watches": ["watch"],
}


def _num(x):
    """'₹1,299.00' / '1299' / '1,299' -> 1299.0; anything else -> None."""
    if x is None:
        return None
    s = re.sub(r"[^\d.\-]", "", str(x).replace(",", ""))
    try:
        return float(s) if s not in ("", "-", ".") else None
    except ValueError:
        return None


def _pick(row, names):
    low = {k.strip().lower(): v for k, v in row.items() if k}
    for n in names:
        v = low.get(n.lower())
        if v not in (None, ""):
            return v.strip()
    return None


def detect_format(header):
    h = {c.strip().lower() for c in header if c}
    if "variant sku" in h and "variant price" in h:
        return "shopify"
    if "regular price" in h and "sku" in h:
        return "woocommerce"
    if {"sku", "price", "cost", "stock"} <= h:
        return "generic"
    raise ValueError("Unrecognised export: expected a Shopify product CSV, a WooCommerce product export, or columns "
                     "sku,name,category,brand,price,cost,stock")


def map_category(text, policy_categories, category_map=None):
    """Exact policy category, then an explicit map entry, then a keyword; None if nothing matches (never a guess)."""
    t = (text or "").strip().lower()
    if not t:
        return None
    if t in policy_categories:
        return t
    for src, dst in (category_map or {}).items():
        if src.strip().lower() == t and dst in policy_categories:
            return dst
    hits = {cat for cat, words in DEFAULT_CATEGORY_MAP.items() if cat in policy_categories and any(w in t for w in words)}
    return hits.pop() if len(hits) == 1 else None


def import_catalogue(path, fmt="auto", policy=None, category_map=None, cost_file=None):
    """Returns (rows for store.csv, issues). Every issue names the line and the reason the product was left out
    (or, for warnings, kept)."""
    policy = policy or json.loads((HERE / "policy.json").read_text(encoding="utf-8"))
    cats = set(policy["min_margin"])
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        header = reader.fieldnames or []
        data = list(reader)
    fmt = detect_format(header) if fmt == "auto" else fmt
    cols = COLUMNS[fmt]
    costs = {}
    if cost_file:
        with open(cost_file, newline="", encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                sku, c = _pick(r, ["sku", "SKU", "Variant SKU"]), _num(_pick(r, ["cost", "Cost", "Cost per item"]))
                if sku and c is not None:
                    costs[sku] = c
    rows, issues, seen, parent = [], [], set(), {}
    for n, r in enumerate(data, start=2):                       # line numbers as a spreadsheet shows them
        if fmt == "shopify":                                     # variant rows repeat only the variant columns
            h = _pick(r, cols["handle"])
            if _pick(r, cols["name"]):
                parent[h] = {k: _pick(r, cols[k]) for k in ("name", "brand", "category")}
            base = parent.get(h, {})
        else:
            base = {}
        sku = _pick(r, cols["sku"])
        name = _pick(r, cols["name"]) or base.get("name")
        if fmt == "shopify" and _pick(r, cols["option"]) and _pick(r, cols["option"]).lower() != "default title":
            name = f"{name}, {_pick(r, cols['option'])}" if name else name
        brand = _pick(r, cols["brand"]) or base.get("brand") or ""
        cat_text = _pick(r, cols["category"]) or base.get("category")
        if cat_text and fmt == "woocommerce":
            # "Clothing > Shirts, Sale": try the first category's levels from the deepest up, keep the first that maps
            levels = [x.strip() for x in cat_text.split(",")[0].split(">")][::-1]
            cat_text = next((x for x in levels if map_category(x, cats, category_map)), levels[0])
        price, stock = _num(_pick(r, cols["price"])), _num(_pick(r, cols["stock"]))
        cost = _num(_pick(r, cols["cost"])) if _pick(r, cols["cost"]) else costs.get(sku)
        why = None
        if not sku:
            why = "no SKU"
        elif sku in seen:
            why = f"duplicate SKU {sku}"
        elif not name:
            why = "no product name"
        elif price is None or price <= 0:
            why = "no valid price"
        elif cost is None or cost < 0:
            why = "no cost (needed for the margin rule; add it to the export or pass --cost-file)"
        elif map_category(cat_text, cats, category_map) is None:
            why = f"category '{cat_text or ''}' does not map to a policy category ({', '.join(sorted(cats))}); add it to --category-map"
        if why:
            issues.append({"line": n, "sku": sku, "level": "skipped", "reason": why})
            continue
        seen.add(sku)
        cat = map_category(cat_text, cats, category_map)
        row = {"sku": sku, "name": name.replace("\n", " "), "category": cat, "brand": brand, "price": int(round(price)),
               "cost": int(round(cost)), "stock": max(0, int(stock)) if stock is not None else 0}
        if stock is None:
            issues.append({"line": n, "sku": sku, "level": "warning", "reason": "no stock column value; imported with stock 0"})
        floor = max(row["price"] * (1 - policy["max_discount"]), row["cost"] / (1 - policy["min_margin"][cat]))
        if floor > row["price"]:
            issues.append({"line": n, "sku": sku, "level": "warning",
                           "reason": f"cost {row['cost']} needs a price of at least {int(floor + 0.999)} for the {cat} margin "
                                     f"rule, above its list price {row['price']}: it can never be sold"})
        rows.append(row)
    return rows, issues


def write_store_csv(rows, out):
    tmp = Path(str(out) + ".tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    tmp.replace(out)


# ------------------------------------------------------------------ orders

def order_from_deal(session_id, lines, store, receipt=None, currency="INR"):
    """The store's order for a closed deal. order_id is stable for the same session and lines, so it doubles as the
    idempotency key: handing the same deal off twice cannot create two orders."""
    items = [{"sku": l["sku"], "name": store[l["sku"]]["name"], "qty": int(l["qty"]), "unit_price": int(l["unit_price"]),
              "line_total": int(l["qty"]) * int(l["unit_price"])} for l in lines]
    key = hashlib.sha256(json.dumps([session_id, sorted((i["sku"], i["qty"], i["unit_price"]) for i in items)]).encode()).hexdigest()[:24]
    order = {"order_id": f"qc-{key}", "source": "quidcraft", "session": str(session_id), "currency": currency,
             "prices_final": True, "lines": items, "total": sum(i["line_total"] for i in items),
             "created": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    if receipt is not None:
        order["receipt"] = receipt                           # the signed deal receipt, for the store's own audit
    return order


def sign(secret, body):
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def verify_signature(secret, body, header):
    """For the receiving side: True only if the header is the HMAC-SHA256 of exactly these bytes."""
    return isinstance(header, str) and hmac.compare_digest(sign(secret, body), header.strip())


class OrderOutbox:
    """Write first, send second. An order is on disk before any network call, and leaves the outbox only when the
    store answers 2xx (sent) or a 4xx other than 408/429 (moved to failed/, with the reason, for a person to fix)."""

    def __init__(self, directory, url=None, secret=None, timeout=10):
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "failed").mkdir(exist_ok=True)
        self.url, self.secret, self.timeout = url, secret, timeout

    def enqueue(self, order):
        p = self.dir / f"{order['order_id']}.json"
        if p.exists() or (self.dir / "sent" / p.name).exists():
            return False                                         # already queued or delivered
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(order, sort_keys=True), encoding="utf-8")
        tmp.replace(p)
        return True

    def pending(self):
        return sorted(self.dir.glob("qc-*.json"))

    def flush(self):
        out = {"sent": 0, "kept": 0, "failed": 0}
        if not self.url:
            out["kept"] = len(self.pending())
            return out
        (self.dir / "sent").mkdir(exist_ok=True)
        for p in self.pending():
            body = p.read_bytes()
            order_id = p.stem
            req = urllib.request.Request(self.url, data=body, method="POST", headers={
                "Content-Type": "application/json", "Idempotency-Key": order_id,
                "X-QuidCraft-Signature": sign(self.secret or "", body)})
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    code = r.status
            except urllib.error.HTTPError as e:
                code = e.code
            except (urllib.error.URLError, OSError):
                code = None
            if code is not None and 200 <= code < 300:
                p.replace(self.dir / "sent" / p.name)
                out["sent"] += 1
            elif code is not None and 400 <= code < 500 and code not in (408, 429):
                p.replace(self.dir / "failed" / p.name)
                (self.dir / "failed" / (p.stem + ".reason.txt")).write_text(f"HTTP {code} from {self.url}\n", encoding="utf-8")
                out["failed"] += 1
            else:
                out["kept"] += 1                                 # network error, 5xx, 408, 429: try again next flush
        return out


def hand_off(session_id, lines, store, receipt=None, outbox_dir=None):
    """Called by the desk when a deal closes. Does nothing unless POS_WEBHOOK_URL is set; never raises."""
    url = os.environ.get("POS_WEBHOOK_URL")
    if not url:
        return None
    try:
        box = OrderOutbox(outbox_dir or os.environ.get("POS_OUTBOX_DIR") or HERE / "data" / "outbox", url,
                          os.environ.get("POS_WEBHOOK_SECRET", ""))
        box.enqueue(order_from_deal(session_id, lines, store, receipt))
        return box.flush()
    except Exception:
        return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("import", help="product export -> store.csv")
    i.add_argument("export")
    i.add_argument("--out", default=str(HERE / "store.csv"))
    i.add_argument("--format", default="auto", choices=["auto", "shopify", "woocommerce", "generic"])
    i.add_argument("--category-map", help="JSON object: platform category -> policy category")
    i.add_argument("--cost-file", help="CSV with sku,cost for platforms that do not export costs")
    f = sub.add_parser("flush", help="send pending orders")
    f.add_argument("--outbox", default=str(HERE / "data" / "outbox"))
    a = ap.parse_args(argv)
    if a.cmd == "import":
        cmap = json.loads(Path(a.category_map).read_text(encoding="utf-8")) if a.category_map else None
        rows, issues = import_catalogue(a.export, a.format, category_map=cmap, cost_file=a.cost_file)
        for x in issues:
            print(f"line {x['line']} {x['sku'] or '-'}: {x['level']}: {x['reason']}")
        if not rows:
            print("No product could be imported; store.csv was not changed.")
            return 1
        write_store_csv(rows, a.out)
        print(f"Imported {len(rows)} products into {a.out}; {sum(x['level'] == 'skipped' for x in issues)} left out. "
              "Restart the desk to load them.")
        return 0
    box = OrderOutbox(a.outbox, os.environ.get("POS_WEBHOOK_URL"), os.environ.get("POS_WEBHOOK_SECRET", ""))
    print(box.flush())
    return 0


if __name__ == "__main__":
    sys.exit(main())
