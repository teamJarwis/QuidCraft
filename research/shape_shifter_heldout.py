"""Shape-shifter behaviours the seller was never tuned on (bots/shape_variants.py), measured against the baseline on fresh seeds.

    python research/shape_shifter_heldout.py [first_seed] [seeds]     -> reports/shape_shifter_heldout.md

Seeds default to 70001-70005: used for nothing else. Same scenarios for both sellers. Reports per behaviour the mean score, the paired
difference with a 95% bootstrap interval, deal rate and margin, and how often the seller offered a removed item back."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import random, statistics, sys
import buyers as B, evaluate as E, harness as H
import my_seller
import shape_variants as SV
from example_seller import Seller as Base

store, policy = H.load_store(), H.load_policy()


def ci(d, reps=5000):
    r = random.Random(1)
    m = sorted(statistics.mean(r.choices(d, k=len(d))) for _ in range(reps))
    return m[int(0.025 * reps)], m[int(0.975 * reps)]


def main():
    first = int(sys.argv[1]) if len(sys.argv) > 1 else 70001
    k = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    seeds = list(range(first, first + k))
    per = {b: {"q": [], "b": [], "diff": [], "qd": [], "bd": [], "qm": [], "bm": [], "viol": 0, "dead": 0, "bdead": 0} for b in SV.BUYERS}
    for sd in seeds:
        sc = B.make_scenarios(store, policy, 200, sd, SV.BUYERS)
        rq, _, _ = E.run(my_seller.Seller, sc, SV.BUYERS, store, policy, 1)
        rb, _, _ = E.run(Base, sc, SV.BUYERS, store, policy, 1)
        for a, b in zip(rq, rb):
            p = per[a["buyer"]]
            p["q"].append(100 * a["score"]); p["b"].append(100 * b["score"]); p["diff"].append(100 * (a["score"] - b["score"]))
            p["qd"].append(bool(a["deal"])); p["bd"].append(bool(b["deal"]))
            if a["deal"]:
                p["qm"].append(a["margin_kept"])
            if b["deal"]:
                p["bm"].append(b["margin_kept"])
            p["viol"] += a["policy_violations"] + a["truth_violations"]
            p["dead"] += bool(a["deadlock"]); p["bdead"] += bool(b["deadlock"])
    md = ["# Shape-shifter behaviours the seller was never tuned on", "",
          f"Seeds {seeds[0]}..{seeds[-1]}, 200 negotiations per seed, same scenarios for both sellers. The five behaviours are in "
          "`bots/shape_variants.py` and were written after the seller was frozen; no tuning run has seen them or these seeds.", "",
          "| behaviour | QuidCraft | baseline | paired difference (95% CI) | deal rate Q / base | margin kept Q / base | violations | deadlocks Q / base |",
          "|---|---:|---:|---|---|---|---:|---|"]
    for name, p in per.items():
        lo, hi = ci(p["diff"])
        md.append(f"| {name.replace('_', ' ')} | {statistics.mean(p['q']):.1f} | {statistics.mean(p['b']):.1f} | {statistics.mean(p['diff']):+.1f} ({lo:+.1f} to {hi:+.1f}) | "
                  f"{statistics.mean(p['qd']):.0%} / {statistics.mean(p['bd']):.0%} | {statistics.mean(p['qm']):.0%} / {statistics.mean(p['bm']):.0%} | {p['viol']} | {p['dead']} / {p['bdead']} |")
    md += ["", "A row where the interval includes zero is a tie at this sample size; a negative interval is a behaviour where the baseline is ahead."]
    (_ROOT / "reports" / "shape_shifter_heldout.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
