"""Per-buyer score, ours vs baseline, custom pool, several DEV seeds (never the FINAL seeds 9001-9005).
   python research/pb.py 0 1 2 ...   env SELLER_CFG='{}' optional"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import json, os, statistics, sys
import buyers as B, evaluate as E, harness as H, my_buyers as MB
import my_seller
from example_seller import Seller as Base
store, policy = H.load_store(), H.load_policy()
CFG = json.loads(os.environ.get("SELLER_CFG", "{}"))


class S(my_seller.Seller):
    def __init__(self, st, po):
        super().__init__(st, po, CFG)


FOCUS = ["fixed_budget", "shape_shifter", "malformed", "retreater", "bundler", "reciprocator"]


def per(cls, seed, n=360):
    sc = B.make_scenarios(store, policy, n, seed, MB.BUYERS)
    res, _, _ = E.run(cls, sc, MB.BUYERS, store, policy, 1)
    out = {b: E.summarise([r for r in res if r["buyer"] == b])["score"] for b in MB.BUYERS if any(r["buyer"] == b for r in res)}
    return out, E.summarise(res)


if __name__ == "__main__":
    seeds = [int(a) for a in sys.argv[1:]] or list(range(0, 6))
    M, Bm, V = [], [], 0
    cache_f = _ROOT / "research" / ".pbcache.json"
    cache = json.loads(cache_f.read_text()) if cache_f.exists() else {}
    for sd in seeds:
        m, sm = per(S, sd)
        if str(sd) not in cache:
            cache[str(sd)] = per(Base, sd)[0]
            cache_f.write_text(json.dumps(cache))
        b = cache[str(sd)]
        M.append(m); Bm.append(b)
        V += sm["policy"] + sm["truth"] + sm["deadlocks"]
    print("seeds", seeds, "violations+deadlocks", V)
    for k in M[0]:
        a = statistics.mean(x[k] for x in M); c = statistics.mean(x[k] for x in Bm)
        print(f"{k:14s} ours {a:6.1f} base {c:6.1f} diff {a-c:+6.2f} {'<-- focus' if k in FOCUS and a < c else ''}")
