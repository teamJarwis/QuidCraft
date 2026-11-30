"""Ablation of the v5.23 decision switches.   python research/v523/ablation.py SPLIT [name=json-config ...]
SPLIT is DEV (tuning) or HOLDOUT/FINAL (confirmation). Every config plays the SAME scenarios (6 buyer families x seeds
x 200), scored by the unmodified evaluate.score_one; paired differences vs the all-off config with bootstrap CIs."""
import json, sys, statistics
from concurrent.futures import ProcessPoolExecutor
from common import *

def job(args):
    split, cfg, fam = args
    import my_seller as M
    seeds = {"DEV": DEV, "HOLDOUT": HOLDOUT, "FINAL": FINAL, "TRAIN": TRAIN}[split]
    cls = type("S", (M.Seller,), {"__init__": lambda self, s, p, config=None, ledger=None: M.Seller.__init__(self, s, p, dict(cfg, **(config or {})), ledger)})
    rows = play(cls, POOLS[fam], seeds, 200)
    return [{k: r[k] for k in ("id", "buyer", "score", "deadlock", "ended", "policy_violations", "truth_violations")} | {"deal": bool(r["deal"]), "fam": fam} for r in rows]

if __name__ == "__main__":
    split = sys.argv[1]
    configs = {"off": {"bundle_opt": False}}
    if "--base-default" in sys.argv:
        sys.argv.remove("--base-default"); configs = {"off": {}}
    for a in sys.argv[2:]:
        k, v = a.split("=", 1)
        configs[k] = json.loads(v)
    with ProcessPoolExecutor(8) as ex:
        keys = [(n, f) for n in configs for f in POOLS]
        outs = list(ex.map(job, [(split, configs[n], f) for n, f in keys]))
    res = {}
    for (n, f), o in zip(keys, outs):
        res.setdefault(n, []).extend(o)
    base = res["off"]
    print(f"split {split}: {len(base)} negotiations per config\n")
    print(f"{'config':22} {'all':>6} " + " ".join(f"{f:>9}" for f in POOLS) + "   diff vs off [95% CI]   p     deadlocks viol")
    for n, rows in res.items():
        per = " ".join(f"{mean_score([r for r in rows if r['fam'] == f]):9.2f}" for f in POOLS)
        m, lo, hi, p = paired_ci(rows, base) if n != "off" else (0, 0, 0, 1)
        print(f"{n:22} {mean_score(rows):6.2f} {per}   {m:+.2f} [{lo:+.2f},{hi:+.2f}] {p:.3f}  {sum(r['deadlock'] for r in rows):5d} {sum(r['policy_violations']+r['truth_violations'] for r in rows):4d}")
    print("\ndifficult buyers (mean score):")
    for b in DIFFICULT + ("cooperative", "hard_bargainer", "manipulator", "llm_like_friendly", "llm_like_hard"):
        print(f"  {b:18} " + "  ".join(f"{n}:{mean_score([r for r in rows if r['buyer'] == b]):6.2f}" for n, rows in res.items()))
    json.dump(res, open(f"/tmp/ablation_{split}.json", "w"))
