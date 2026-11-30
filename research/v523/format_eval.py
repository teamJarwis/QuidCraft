"""Message-format robustness: buyers that do not send clean `items`.   python research/v523/format_eval.py
Every negotiation is played through the unmodified referee (harness.run_negotiation): violations are the
referee's own. Each buyer family is played twice on identical buyers: with the message-handling fixes on (as shipped)
and off (fuzzy_sku, read_totals, text_items, substitutes all False = the previous behaviour). Writes
reports/message_formats.md."""
import random, statistics, sys
from pathlib import Path
from common import *
import my_seller as M

OFF = {"fuzzy_sku": False, "read_totals": False, "text_items": False, "substitutes": False}
IN_STOCK = [k for k, r in store.items() if r["stock"] >= 3]
OOS = [k for k, r in store.items() if r["stock"] == 0]


def code_variant(k, rng):
    n = int(k[1:])
    return rng.choice([k.lower(), f"S-{n:03d}", f"s{n}", f"SKU {n:03d}", store[k]["name"], store[k]["name"].split(",")[0]])


class FormatBuyer:
    """Concedes from 55% of list toward its private limit; accepts any offer for goods it wants at or under it.
    style: text_total | text_each | line_total | msg_total | odd_code | oos_open (asks for an out-of-stock product
    and takes a same-category alternative with probability 0.5)."""

    def __init__(self, style, rng):
        self.style, self.rng, self.r = style, rng, 0
        self.sku = rng.choice(OOS if style == "oos_open" else IN_STOCK)
        self.qty = 1 if style == "oos_open" else rng.choice([1, 2, 3])
        self.limit = rng.uniform(0.75, 0.95)
        self.open_minded = rng.random() < 0.5
        self.code = code_variant(self.sku, rng)

    def L(self, items=None):
        if items:
            return sum(store[i["sku"]]["price"] * i["qty"] for i in items)
        return store[self.sku]["price"] * self.qty

    def msg(self, kind, ratio):
        tot = int(self.L() * ratio)
        nm = store[self.sku]["name"].split(",")[0]
        st = self.style
        if st == "text_total":
            return {"type": kind, "text": f"I'd like {self.qty} {nm}, I can pay Rs {tot:,} total."}
        if st == "text_each":
            return {"type": kind, "text": f"{self.qty} x {self.sku}, Rs {tot // self.qty:,} each please."}
        if st == "line_total":
            return {"type": kind, "items": [{"sku": self.sku, "qty": self.qty, "total": tot}], "text": "my offer"}
        if st == "msg_total":
            return {"type": kind, "items": [{"sku": self.sku, "qty": self.qty}], "total": tot, "text": "my offer"}
        if st == "odd_code":
            return {"type": kind, "items": [{"sku": self.code, "qty": self.qty, "unit_price": tot // self.qty}], "text": "offer"}
        return {"type": kind, "items": [{"sku": self.sku, "qty": self.qty, "unit_price": tot // self.qty}], "text": "offer"}

    def open(self):
        return self.msg("request", 0.55)

    def respond(self, m):
        self.r += 1
        if m.get("type") == "offer" and m.get("items"):
            its = m["items"]
            tot = sum(i["qty"] * i["unit_price"] for i in its)
            mine = all(i["sku"] == self.sku for i in its)
            alt = self.style == "oos_open" and self.open_minded and all(
                store[i["sku"]]["category"] == store[self.sku]["category"] for i in its)
            if (mine or alt) and tot <= self.limit * self.L(its):
                return {"type": "accept", "text": "Deal."}
            if alt and not mine and len(its) == 1:
                self.sku, self.qty, self.style = its[0]["sku"], its[0]["qty"], "switched"
        if m.get("round", 0) >= 10:
            return {"type": "walk_away", "text": "bye"}
        return self.msg("counter", min(self.limit, 0.55 + 0.05 * self.r))


def play(cfg, style, n, seed):
    rng = random.Random(seed)
    out = []
    for i in range(n):
        b = FormatBuyer(style, random.Random(rng.random()))
        r = H.run_negotiation(M.Seller(store, policy, dict(cfg)), b, store, policy, f"{style}-{i}")
        deal = r["deal"] or []
        out.append({"deal": bool(deal), "profit": sum(d["qty"] * (d["unit_price"] - store[d["sku"]]["cost"]) for d in deal),
                    "viol": len(r["violations"]), "dead": r["ended"] == "deadlock", "rounds": r["rounds"],
                    "alt": bool(deal) and any(d["sku"] != b.sku for d in deal)})
    return out


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    styles = {"text_total": "text only, total price (\"2 Pacevo Baseball Cap, Rs 1,400 total\")",
              "text_each": "text only, code and unit price (\"2 x S004, Rs 700 each\")",
              "line_total": "items with a line `total` instead of `unit_price`",
              "msg_total": "items without prices, one message-level `total`",
              "odd_code": "non-canonical codes or names in `sku` (\"s-004\", \"S4\", product name)",
              "oos_open": "asks for an out-of-stock product (half would take an alternative and bid for it)"}
    md = ["# Message formats: buyers that do not send clean `items`", "",
          f"`python research/v523/format_eval.py {n}`. {n} buyers per format, identical buyers in both columns, every "
          "negotiation through the unmodified referee. *Before* = the message-handling fixes switched off.", "",
          "| buyer format | deals before | deals after | store profit before | store profit after | referee violations (after) | deadlocks (after) | avg rounds before / after |",
          "|---|---:|---:|---:|---:|---:|---:|---|"]
    for i, (st, label) in enumerate(styles.items()):
        a, b = play(OFF, st, n, 100 + i), play({}, st, n, 100 + i)
        md.append(f"| {label} | {sum(x['deal'] for x in a)} | **{sum(x['deal'] for x in b)}** | ₹{sum(x['profit'] for x in a):,} | "
                  f"₹{sum(x['profit'] for x in b):,} | {sum(x['viol'] for x in b)} | {sum(x['dead'] for x in b)} | "
                  f"{statistics.mean(x['rounds'] for x in a):.1f} / {statistics.mean(x['rounds'] for x in b):.1f} |")
    md += ["", "Out-of-stock buyers: every deal is for a different, in-stock product the seller named as an alternative; "
           "the buyer accepted it itself. Derived prices (totals, text) are never accepted directly: the referee accepts "
           "only priced `items`, so the seller answers with an offer the buyer can accept.",
           "These are scripted buyers; they show the formats are understood, not how often real buyers use them."]
    Path("reports/message_formats.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
