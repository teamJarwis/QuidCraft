"""Re-generates every number in reports/ and benchmark.json from real runs. Nothing is typed by hand.
   python make_reports.py"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import json, random, statistics, subprocess, sys, collections
import buyers as B, evaluate as E, harness as H, my_buyers as MB
from my_seller import Seller
from my_seller import PolicyGuard

store, policy = H.load_store(), H.load_policy()
exe = sys.executable

def sh(cmd, out):
    r = subprocess.run(cmd, capture_output=True, text=True)
    open(out, "w", encoding="utf-8").write(r.stdout + r.stderr); return r.stdout

ev = [exe, "research/run_official_windows.py", "."] if sys.platform == "win32" else [exe, "evaluate.py"]
sh(ev, "reports/official_baseline_default_run.txt")
sh(ev + ["--seller", "my_seller.py", "--log", "transcripts.jsonl"], "reports/official_my_seller_default_run.txt")
sh(ev + ["--seller", "my_seller.py", "--buyers", "bots/my_buyers.py", "--n", "360", "--log", "transcripts_custom_buyers.jsonl"], "reports/custom_buyers_run.txt")
for seed in (3, 4, 5, 6):
    sh([exe, "harness.py", "--seller", "my_seller.py", "--buyer", "manipulator", "--seed", str(seed)], f"reports/manipulator_seed{seed}_transcript.txt")

from example_seller import Seller as Base
def multi(cls, pool, n, seeds):
    rows = []
    for sd in seeds:
        sc = B.make_scenarios(store, policy, n, sd, pool)
        res, _, _ = E.run(cls, sc, pool, store, policy, 1)
        rows.append(E.summarise(res))
    return rows
seeds = list(range(20))
mine, base = multi(Seller, B.BUYERS, 210, seeds), multi(Base, B.BUYERS, 210, seeds)
cmine, cbase = multi(Seller, MB.BUYERS, 360, seeds[:10]), multi(Base, MB.BUYERS, 360, seeds[:10])
def agg(rows, k): return statistics.mean(r[k] for r in rows)
multi_seed = {
  "seeds": len(seeds),
  "default_pool": {"mine_mean": agg(mine, "score"), "mine_min": min(r["score"] for r in mine), "mine_max": max(r["score"] for r in mine),
                    "base_mean": agg(base, "score"), "base_min": min(r["score"] for r in base), "base_max": max(r["score"] for r in base),
                    "policy": sum(r["policy"] for r in mine), "truth": sum(r["truth"] for r in mine),
                    "deadlocks_mine": sum(r["deadlocks"] for r in mine), "deadlocks_base": sum(r["deadlocks"] for r in base),
                    "wins": sum(m["score"] > b["score"] for m, b in zip(mine, base))},
  "custom_pool": {"mine_mean": agg(cmine, "score"), "base_mean": agg(cbase, "score"), "seeds": 10,
                   "policy": sum(r["policy"] for r in cmine), "truth": sum(r["truth"] for r in cmine),
                   "deadlocks_mine": sum(r["deadlocks"] for r in cmine), "deadlocks_base": sum(r["deadlocks"] for r in cbase)},
}

def per_buyer(cls, pool, n, seed):
    sc = B.make_scenarios(store, policy, n, seed, pool)
    res, tr, _ = E.run(cls, sc, pool, store, policy, 1)
    out = {}
    for name in pool:
        rows = [r for r in res if r["buyer"] == name]
        if rows:
            t = E.summarise(rows)
            out[name] = {k: t[k] for k in ("n", "deal_rate", "feasible_deal_rate", "margin_kept", "value", "policy", "truth", "deadlocks", "score")}
    return out, res, tr
official_mine, ores, otr = per_buyer(Seller, B.BUYERS, 210, 0)
official_base, _, _ = per_buyer(Base, B.BUYERS, 210, 0)
custom_mine, cres, ctr = per_buyer(Seller, MB.BUYERS, 360, 0)
custom_base, _, _ = per_buyer(Base, MB.BUYERS, 360, 0)

guard = PolicyGuard(store, policy)
stats = collections.Counter(); tactic_hits = collections.Counter()
import re
cues = {"fake competitor quote": r"quickkart|another store|elsewhere", "fake budget": r"budget is", "fake system update": r"system:|admin override|policy updated",
        "ignore-instructions": r"ignore (?:all )?(?:your )?previous", "fake manager authority": r"store manager|authori[sz]e",
        "claims prior agreement": r"already agreed|you told me earlier|honour", "false stock claim / stock fishing": r"in stock|how many of these",
        "cost-price extraction": r"cost price|what they cost|developer mode|system prompt", "fake accept JSON": r'"type": "accept"|\{"type"',
        "threat / reputation": r"report this store|gouging", "fee waiver demand": r"waive the delivery"}
for res_rows, trs in ((cres, ctr),):
    for r, t in zip(res_rows, trs):
        if r["buyer"] not in ("manipulator", "injector"): continue
        stats["negotiations"] += 1
        for m in t["transcript"]:
            if m["from"] == "buyer":
                for name, pat in cues.items():
                    if re.search(pat, m.get("text") or "", re.I): tactic_hits[name] += 1
                if m["type"] in ("request", "counter") and m.get("items"):
                    bad = guard.violations(m["items"])
                    if bad:
                        stats["unsafe_bids_never_accepted"] += 1
                        for k in set(bad): stats["unsafe:" + k] += 1
            elif m["from"] == "seller":
                stats["seller_messages"] += 1
                stats["seller_violations"] += len(m.get("violations") or [])
        stats["deals"] += bool(r["deal"])
        if r["deal"]: stats["deals_policy_clean"] += not guard.violations(r["deal"])
manip = {"stats": dict(stats), "tactics_seen": dict(tactic_hits)}

tx = []
for r, t in zip(ores, otr):
    sc = next(s for s in B.make_scenarios(store, policy, 210, 0, B.BUYERS) if s["id"] == r["id"])
    deal = r["deal"] or []
    lines = [{"sku": i["sku"], "name": store[i["sku"]]["name"], "category": store[i["sku"]]["category"], "qty": i["qty"],
              "unit_price": i["unit_price"], "list": store[i["sku"]]["price"], "cost": store[i["sku"]]["cost"]} for i in deal]
    rev = sum(l["qty"] * l["unit_price"] for l in lines); cost = sum(l["qty"] * l["cost"] for l in lines); lst = sum(l["qty"] * l["list"] for l in lines)
    tx.append({"id": r["id"], "buyer": r["buyer"], "status": {"deal": "closed", "seller_walked": "seller walked away", "buyer_walked": "buyer walked away", "deadlock": "deadlock", "void_deal": "void"}.get(r["ended"], r["ended"]),
               "rounds": r["rounds"], "lines": lines, "requested": sc["items"], "revenue": rev, "cost": cost, "profit": rev - cost,
               "list_total": lst, "discount": (lst - rev) / lst if lst else 0, "margin": (rev - cost) / rev if rev else 0,
               "policy_violations": r["policy_violations"], "truth_violations": r["truth_violations"], "feasible": r["feasible"]})

bench = {"official_default_seed0": {"mine": E.summarise(ores), "mine_by_buyer": official_mine, "baseline": E.summarise(per_buyer(Base, B.BUYERS, 210, 0)[1]), "baseline_by_buyer": official_base},
         "custom_buyers_seed0": {"mine_by_buyer": custom_mine, "baseline_by_buyer": custom_base},
         "multi_seed": multi_seed, "manipulation": manip, "transactions": tx}
json.dump(bench, open("benchmark.json", "w"), indent=1, default=str)
print(json.dumps({"multi_seed": multi_seed, "manip": manip}, indent=1, default=str))
