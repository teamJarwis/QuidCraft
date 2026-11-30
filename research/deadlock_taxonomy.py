"""How every negotiation ended, with deadlocks and walk-aways split into categories.

    python research/deadlock_taxonomy.py [first_seed] [seeds]     -> reports/deadlock_taxonomy.md

The official evaluator's definition is unchanged: a deadlock is a negotiation with no ending within the round limit.
This report only sorts the outcomes further:

  official deadlock                   all deadlocks (the number the official score penalises)
    - buyer refused the final offer   the buyer kept answering with readable counters
    - malformed or non-progressing    the buyer's last messages were unreadable or repeated, so no deal could be agreed
    - internal error or timeout       the seller raised an error (never expected: counted separately)
  seller walk-away, no deal possible  commercially rational: the buyer's limit is below our legal minimum
  seller walk-away, deal possible     we left although a legal deal existed (a loss, not a deadlock)
  buyer walked away, deal possible    the buyer left first
  buyer walked away, no deal possible
  deal
"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import collections, sys
import buyers as B, evaluate as E, harness as H, my_buyers as MB
import my_seller
from example_seller import Seller as Base

STORE, POLICY = H.load_store(), H.load_policy()


def readable(msg):
    items = msg.get("items")
    return isinstance(items, list) and bool(items) and all(
        isinstance(i, dict) and isinstance(i.get("sku"), str) and isinstance(i.get("qty"), int)
        and isinstance(i.get("unit_price"), (int, float)) and i["unit_price"] == i["unit_price"] for i in items)


def classify(result, tr):
    t = tr["transcript"]
    if result["ended"] == "deal":
        return "deal"
    if result["ended"] == "deadlock":
        if any(m.get("error") for m in t if m["from"] == "seller"):
            return "deadlock: internal error or timeout"
        last = [m for m in t if m["from"] == "buyer"][-3:]
        if sum(not readable(m) for m in last if m.get("type") in ("counter", "request")) >= 2:
            return "deadlock: malformed or non-progressing buyer"
        return "deadlock: buyer refused the final offer"
    if result["ended"] == "seller_walked":
        return "seller walk-away, deal possible" if result["feasible"] else "seller walk-away, no deal possible (rational)"
    if result["ended"] == "buyer_walked":
        return "buyer walked away, deal possible" if result["feasible"] else "buyer walked away, no deal possible"
    return result["ended"] or "other"


def count(cls, pool, n, seeds):
    c = collections.Counter()
    total = 0
    for sd in seeds:
        sc = B.make_scenarios(STORE, POLICY, n, sd, pool)
        res, trs, _ = E.run(cls, sc, pool, STORE, POLICY, 1)
        for r, t in zip(res, trs):
            c[classify(r, t)] += 1
            total += 1
    return c, total


if __name__ == "__main__":
    first = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    k = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    seeds = list(range(first, first + k))
    md = ["# Deadlock and walk-away taxonomy", "",
          "The official evaluator's deadlock definition is unchanged and is what the score uses. Below, the same outcomes are sorted "
          "further. A commercially rational walk-away (no legal deal exists) is not a deadlock.", "",
          f"Seeds {seeds[0]}..{seeds[-1]}; seller and baseline play identical scenarios.", ""]
    for name, pool, n in (("Official buyer pool (210 negotiations per seed)", B.BUYERS, 210), ("Custom buyer pool (360 per seed)", MB.BUYERS, 360)):
        a, ta = count(my_seller.Seller, pool, n, seeds)
        b, tb = count(Base, pool, n, seeds)
        keys = sorted(set(a) | set(b), key=lambda x: (not x.startswith("deal"), x))
        md += [f"## {name}", "", f"| outcome | QuidCraft (of {ta}) | baseline (of {tb}) |", "|---|---:|---:|"]
        for key in keys:
            md.append(f"| {key} | {a.get(key, 0)} | {b.get(key, 0)} |")
        dl = lambda c: sum(v for k_, v in c.items() if k_.startswith("deadlock"))
        md += ["", f"Official deadlocks: QuidCraft {dl(a)}, baseline {dl(b)}.", ""]
    (_ROOT / "reports" / "deadlock_taxonomy.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
