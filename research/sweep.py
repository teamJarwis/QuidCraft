import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import itertools, statistics, sys, random
import buyers as B, evaluate as E, harness as H
from my_seller import Seller

store, policy = H.load_store(), H.load_policy()
seeds = [0, 1, 2, 3]
def score(cfg):
    tot = []; viol = 0; dl = 0
    for sd in seeds:
        sc = B.make_scenarios(store, policy, 210, sd, B.BUYERS)
        mk = lambda s, p, cfg=cfg: Seller(s, p, cfg)
        res, _, _ = E.run(mk, sc, B.BUYERS, store, policy, 1)
        sm = E.summarise(res)
        tot.append(sm["score"]); viol += sm["policy"] + sm["truth"]; dl += sm["deadlocks"]
    return statistics.mean(tot), viol, dl

grid = itertools.product([0.9, 0.97, 1.0], [0.7, 1.0, 1.5, 2.2], [0.0, 0.25, 0.5], [0.6, 0.8, 0.95])
rows = []
for o, g, p, a in grid:
    cfg = dict(open_stance=o, gamma=g, pull=p, accept_frac=a)
    s, v, d = score(cfg)
    rows.append((s, v, d, cfg))
rows.sort(key=lambda r: -r[0])
for r in rows[:8]: print(round(r[0], 2), r[1], r[2], r[3])
print("worst", round(rows[-1][0], 2), rows[-1][3])
