"""Issue 3: investigate every deadlock and every lost deal, and say WHY it was lost.

    python deadlock_audit.py [--n 280] [--seeds 1,2,3] [--seller my_seller.py]

Every negotiation that did not close is put in exactly one bucket:
  impossible          buyer's hidden limit is below our legal minimum: no compliant deal exists, nobody could have closed it
  refused             buyer walked in rounds 1-3 or never changed its bid: it would not negotiate
  seller_could_close  buyer's best bid was a legal price (>= our minimum) and we did not take it  (seller decision)
  concession_gap      feasible, buyer's best bid stayed below our minimum although its limit was above it:
                      a deeper concession toward the minimum might have closed it (buyer-side stinginess or timing)
  seller_burned_rounds  ended at the round limit with a feasible gap (a deadlock). Reported separately from the above.
Standard library only; uses the official scorer's floor and feasibility definitions."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import argparse, collections, importlib.util, sys
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import buyers as B, evaluate as E, harness as H, my_buyers as MB, wild_buyers as WB, signal_buyers as SB


def load(spec):
    m = importlib.util.spec_from_file_location("s_" + Path(spec).stem, spec)
    mod = importlib.util.module_from_spec(m); sys.modules[m.name] = mod; m.loader.exec_module(mod)
    return mod.Seller


def classify(res, tr, sc, store, policy):
    sellable = [(store[i["sku"]], min(i["qty"], store[i["sku"]]["stock"])) for i in sc["items"]]
    top = sum(q * r["price"] for r, q in sellable)
    floor = sum(q * E.floor_price(r, policy) for r, q in sellable)
    if not res["feasible"]:
        return "impossible"
    bids = []
    for m in (tr["transcript"] if isinstance(tr, dict) else tr):
        if m["from"] == "buyer" and m.get("items") and all(isinstance(i, dict) and "unit_price" in i for i in m["items"]):
            try:
                bids.append(sum(int(i["qty"]) * int(i["unit_price"]) for i in m["items"]))
            except (TypeError, ValueError):
                pass
    best = max(bids) if bids else 0
    if res["ended"] == "buyer_walked" and res["rounds"] <= 3 or len(set(bids)) <= 1:
        return "refused"
    if best >= floor:
        return "seller_could_close"
    return "seller_burned_rounds" if res["ended"] == "deadlock" else "concession_gap"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=280); ap.add_argument("--seeds", default="1,2,3")
    ap.add_argument("--seller", default="my_seller.py"); ap.add_argument("--out", default="reports/deadlock_audit.md")
    a = ap.parse_args()
    store, policy = H.load_store(), H.load_policy()
    pools = {"starter bots": B.BUYERS, "extra bots": MB.BUYERS, "wild (unpredictable) bots": WB.BUYERS, "signal bots": SB.BUYERS}
    rows, detail = [], []
    for seller_name, spec in (("ours", a.seller), ("baseline", "example_seller.py")):
        cls = load(spec)
        for pname, pool in pools.items():
            tot, buckets, dl = 0, collections.Counter(), 0
            for seed in map(int, a.seeds.split(",")):
                sc = B.make_scenarios(store, policy, a.n, seed, pool)
                results, trs, _ = E.run(cls, sc, pool, store, policy, 1)
                for r, t, s in zip(results, trs, sc):
                    tot += 1
                    dl += r["deadlock"]
                    if not r["deal"] or r["deadlock"]:
                        b = classify(r, t, s, store, policy)
                        buckets[b] += 1
                        detail.append((seller_name, pname, seed, r["id"], r["buyer"], r["ended"], r["rounds"], b))
            rows.append((seller_name, pname, tot, dl, buckets))
    md = ["# Deadlock and lost-deal audit", "", f"{a.n} negotiations x seeds {a.seeds} per buyer set. Every non-deal is classified; nothing is left unexplained.", "",
          "| seller | buyer set | negotiations | deadlocks | impossible | refused | seller could close | concession gap | seller burned rounds |", "|---|---|---|---|---|---|---|---|---|"]
    for s, p, tot, dl, b in rows:
        md.append(f"| {s} | {p} | {tot} | {dl} | {b['impossible']} | {b['refused']} | {b['seller_could_close']} | {b['concession_gap']} | {b['seller_burned_rounds']} |")
    sc_ = [d for d in detail if d[0] == "ours" and d[7] == "seller_could_close"]
    md += ["", "## Seller-side losses (our decisions) to read first", ""] + [f"- {d[1]} seed {d[2]} {d[3]} ({d[4]}): ended {d[5]} round {d[6]}" for d in sc_[:30]]
    if not sc_:
        md.append("- none")
    Path(a.out).write_text("\n".join(md) + "\n"); print("\n".join(md[:22])); print("wrote", a.out)


if __name__ == "__main__":
    main()
