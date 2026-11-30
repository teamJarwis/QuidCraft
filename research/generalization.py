"""Issue 2: does the engine hold up on buyers it was not tuned on?   python generalization.py
Tuning used seeds 1-20 and the starter bots. This runs fresh seeds (101-105) on every buyer family, including the
unpredictable ones in wild_buyers.py (non-monotone concessions, late jumps, early walk-aways, changing baskets,
stalling), against the baseline, scored with the unmodified evaluate.score_one. Writes reports/generalization.md."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import statistics, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import buyers as B, evaluate as E, harness as H, my_buyers as MB, wild_buyers as WB, signal_buyers as SB, anchor_buyers as AB, llm_like_buyers as LL, my_seller as M, example_seller as X

store, policy = H.load_store(), H.load_policy()
pools = {"starter bots": B.BUYERS, "extra bots (shape-shifter, malformed, injector, bundler...)": MB.BUYERS,
         "wild bots (unpredictable concessions, changing baskets, early walk-aways)": WB.BUYERS, "signal bots (truthful and bluffing claims)": SB.BUYERS,
         "budget-claim bots (fake vs honest \"final budget\")": AB.BUYERS,
         "LLM-like bots (copy the live Groq buyers: near-limit bids, leave after ~3 exchanges)": LL.BUYERS}
SEEDS = (101, 102, 103, 104, 105)
md = ["# Generalization on held-out seeds", "", f"Seeds {SEEDS}, 200 negotiations each, never used for tuning. Unmodified official scorer.", "",
      "| buyer family | n | ours | baseline | gain | ours: violations | ours: deadlocks | baseline: deadlocks |", "|---|---|---|---|---|---|---|---|"]
per_buyer = {}
for name, pool in pools.items():
    sc = []
    for s in SEEDS:
        sc += B.make_scenarios(store, policy, 200, s, pool)
    ro, _, _ = E.run(M.Seller, sc, pool, store, policy, 1)
    rb, _, _ = E.run(X.Seller, sc, pool, store, policy, 1)
    o, b = 100 * statistics.mean(r["score"] for r in ro), 100 * statistics.mean(r["score"] for r in rb)
    md.append(f"| {name} | {len(sc)} | {o:.1f} | {b:.1f} | {o - b:+.1f} | {sum(r['policy_violations'] + r['truth_violations'] for r in ro)} | {sum(r['deadlock'] for r in ro)} | {sum(r['deadlock'] for r in rb)} |")
    for k in pool:
        xs = [(a["score"], c["score"]) for a, c in zip(ro, rb) if a["buyer"] == k]
        per_buyer[k] = (len(xs), 100 * statistics.mean(x[0] for x in xs), 100 * statistics.mean(x[1] for x in xs))
md += ["", "## By individual buyer", "", "| buyer | n | ours | baseline | gain |", "|---|---|---|---|---|"]
for k, (n, o, b) in per_buyer.items():
    md.append(f"| {k} | {n} | {o:.1f} | {b:.1f} | {o - b:+.1f} |")
weak = [k for k, (n, o, b) in per_buyer.items() if o < b - 0.5]
md += ["", "Buyers where the baseline is ahead: " + (", ".join(weak) if weak else "none") + ".",
       "Why the baseline wins on `shape_shifter`, `bundler` and `basket_changer`: these bots drop items mid-negotiation but still accept the full original basket. The baseline ignores the change and sells them items they said they no longer wanted; our seller follows the buyer's new basket. We keep that behaviour on purpose: a real shopper (or an LLM buyer) who drops an item does not want it pushed back.",
       "Low scores on `silent_staller`, `early_leaver` and `impossible` are buyers that never reach our legal minimum or leave early; see `reports/deadlock_audit.md`."]
Path("reports/generalization.md").write_text("\n".join(md) + "\n"); print("\n".join(md))
