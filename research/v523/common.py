"""Shared setup for the v5.23 experiments.

Seed provenance (never mixed):
  TRAIN    3000-3009  fitting the opponent-intelligence models (labels come from completed negotiations)
  DEV      4001-4005  every design / tuning decision for the difficult-buyer and bundle work
  HOLDOUT  101-105    the published generalization seeds (reported, never tuned on)
  FINAL    9001-9005  untouched; run once, at the end, for the judge-facing report
The official evaluate.py run (seed 0, n=210) is reported as-is; it was used for tuning in earlier versions."""
import os, sys, statistics
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for d in ("app", "research", "llm", "bots", ""):
    p = str(ROOT / d)
    if p not in sys.path:
        sys.path.insert(0, p)
os.chdir(ROOT)
import buyers as B, evaluate as E, harness as H
import my_buyers as MB, wild_buyers as WB, signal_buyers as SB, anchor_buyers as AB, llm_like_buyers as LL

TRAIN = tuple(range(3000, 3010))
DEV = (4001, 4002, 4003, 4004, 4005)
HOLDOUT = (101, 102, 103, 104, 105)
FINAL = (9001, 9002, 9003, 9004, 9005)

store, policy = H.load_store(), H.load_policy()
POOLS = {"starter": B.BUYERS, "extra": MB.BUYERS, "wild": WB.BUYERS, "signal": SB.BUYERS,
         "budget": AB.BUYERS, "llm_like": LL.BUYERS}
ALL = {}
for p in POOLS.values():
    ALL.update(p)
DIFFICULT = ("shape_shifter", "early_leaver", "noisy_walker", "bundler", "basket_changer")


def scenarios(pool, seeds, n=200):
    out = []
    for s in seeds:
        sc = B.make_scenarios(store, policy, n, s, pool)
        for x in sc:
            x["id"] = f"{s}-{x['id']}"
        out += sc
    return out


def play(seller_cls, pool, seeds, n=200, keep=False):
    sc = scenarios(pool, seeds, n)
    rows, tr, times = E.run(seller_cls, sc, pool, store, policy, 1)
    return (rows, tr, times, sc) if keep else rows


def mean_score(rows):
    return 100 * statistics.mean(r["score"] for r in rows) if rows else float("nan")


def paired_ci(a, b, n_boot=4000, seed=7):
    """Mean of paired differences (a-b, x100) with a percentile bootstrap 95% CI, and a sign-flip permutation p-value."""
    import random
    d = [100 * (x["score"] - y["score"]) for x, y in zip(a, b)]
    m = statistics.mean(d)
    rng = random.Random(seed)
    boots = sorted(statistics.mean(rng.choices(d, k=len(d))) for _ in range(n_boot))
    lo, hi = boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot) - 1]
    nz = [x for x in d if x]
    obs = abs(sum(nz))
    hits = sum(abs(sum(x if rng.random() < .5 else -x for x in nz)) >= obs - 1e-12 for _ in range(n_boot))
    return m, lo, hi, (hits + 1) / (n_boot + 1)
