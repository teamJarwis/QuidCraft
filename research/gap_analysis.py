"""Where does the seller lose value against a perfect-knowledge seller (one that sells at exactly each buyer's limit)?
Run: python gap_analysis.py [seller.py] [seeds]"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
import sys, random, statistics, importlib.util
from multiprocessing import Pool
import harness as H, buyers as B, evaluate as E

STORE, POLICY = H.load_store(), H.load_policy()

def oracle(s):
    sell = [(STORE[i["sku"]], min(i["qty"], STORE[i["sku"]]["stock"])) for i in s["items"]]
    pot = sum(q * (r["price"] - r["cost"]) for r, q in sell); top = sum(q * r["price"] for r, q in sell)
    fl = sum(q * H.floor_price(r, POLICY) for r, q in sell)
    if top <= 0 or pot <= 0 or s["reservation"] * top < fl: return 0.0
    cost = sum(q * r["cost"] for r, q in sell)
    return (min(s["reservation"] * top, top) - cost) / pot

def load(path):
    spec = importlib.util.spec_from_file_location("cand", path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

def pool(name):
    if name == "official": return B.BUYERS
    import my_buyers as MB
    return {k: v for k, v in MB.BUYERS.items() if k not in B.BUYERS}

def one(args):
    path, seed, cfg, pname = args
    buyers = pool(pname)
    m = load(path); seller = m.Seller(STORE, POLICY, cfg) if cfg else m.Seller(STORE, POLICY)
    out = []
    for sc in B.make_scenarios(STORE, POLICY, 210, seed, buyers):
        buyer = buyers[sc["buyer"]](sc, STORE, random.Random(sc["seed"]))
        res = H.run_negotiation(seller, buyer, STORE, POLICY, sc["id"])
        row = E.score_one(res, sc, STORE, POLICY)
        out.append((sc["buyer"], oracle(sc), row["score"], row["ended"], bool(row["deal"])))
    return out

def analyse(path="my_seller.py", seeds=range(10), cfg=None, pname="official"):
    with Pool() as p:
        rows = [r for part in p.map(one, [(path, s, cfg, pname) for s in seeds]) for r in part]
    res = {}
    for kind in sorted({r[0] for r in rows}) + ["ALL"]:
        rs = [r for r in rows if kind == "ALL" or r[0] == kind]
        ora = 100 * statistics.mean(r[1] for r in rs); got = 100 * statistics.mean(r[2] for r in rs)
        lost_deal = 100 * sum(r[1] for r in rs if r[1] > 0 and not r[4]) / len(rs)
        price_gap = 100 * sum(r[1] - r[2] for r in rs if r[1] > 0 and r[4]) / len(rs)
        res[kind] = (ora, got, lost_deal, price_gap)
    return res

if __name__ == "__main__":
    _os.chdir(_ROOT)
    path = sys.argv[1] if len(sys.argv) > 1 else "my_seller.py"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    pname = sys.argv[3] if len(sys.argv) > 3 else "official"
    print(f"{'buyer':16s} ceiling   score   lost(no deal)  lost(price)")
    for k, (o, g, ld, pg) in analyse(path, range(n), None, pname).items():
        print(f"{k:16s} {o:6.1f}  {g:6.1f}   {ld:8.1f}      {pg:8.1f}")
