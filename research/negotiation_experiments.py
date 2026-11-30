"""Negotiation-intelligence experiments: each configuration of the seller's switches, scored per buyer type against the baseline on the
same scenarios.

    python research/negotiation_experiments.py [first_seed] [seeds]     -> reports/negotiation_experiments.md

Pools: the custom buyers (shape-shifter, bundler, retreater, malformed, ...) and the "wild" buyers (noisy walker, late jumper, early
leaver, basket changer, silent staller, exact price, anchor dropper). Seeds default to 40-44: fresh development seeds, none of them
the held-out seeds 20001-20005 or any seed used in earlier tuning. A switch is adopted only if it helps its target buyers, does not
hurt the rest, keeps policy and truthfulness violations at zero, and then also holds on seeds it was not chosen on."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import statistics, sys
import buyers as B, evaluate as E, harness as H, my_buyers as MB, wild_buyers as WB
import my_seller
from example_seller import Seller as Base

store, policy = H.load_store(), H.load_policy()
POOL = dict(MB.BUYERS)
POOL.update(WB.BUYERS)
import shape_variants as SV
POOL.update(SV.BUYERS)
import llm_like_buyers as LL
POOL.update({"ll_" + k: v for k, v in LL.BUYERS.items()})
CONFIGS = [
    ("default (as submitted)", {}),
    ("noise_adaptive: last-round judgement of jittery buyers", {"noise_adaptive": True}),
    ("noise_adaptive + robust_final", {"noise_adaptive": True, "robust_final": True}),
    ("basket_reset: new curve after a material basket change", {"basket_reset": True}),
    ("basket_reset + per-basket memory", {"basket_reset": True, "basket_memory": True}),
    ("noisy_buffer 0.02 (stay closer to a jittery buyer's best bid)", {"noisy_buffer": 0.02}),
    ("noisy_buffer 0.07", {"noisy_buffer": 0.07}),
    ("ablation: keep_offer off (shape-shifter treatment removed)", {"keep_offer": False}),
    ("ablation: plan_margin 0 (no earlier close for non-accelerating buyers)", {"plan_margin": 0}),
    ("ablation: patient_hazard None (usual leave-risk for patient buyers)", {"patient_hazard": None}),
]


if _os.environ.get("NEG_CONFIGS"):
    import json as _json
    CONFIGS = [(json_name, cfg) for json_name, cfg in _json.loads(_os.environ["NEG_CONFIGS"])]


def scores(cls, cfg, seed, n=200):
    sc = B.make_scenarios(store, policy, n, seed, POOL)

    class S(cls):
        def __init__(self, st, po):
            super().__init__(st, po, cfg)
    res, _, _ = E.run(S if cfg is not None and cls is not Base else cls, sc, POOL, store, policy, 1)
    out = {b: E.summarise([r for r in res if r["buyer"] == b])["score"] for b in POOL if any(r["buyer"] == b for r in res)}
    s = E.summarise(res)
    return out, s["policy"] + s["truth"], s["deadlocks"]


def main():
    first = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    k = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    seeds = list(range(first, first + k))
    base = [scores(Base, None, sd)[0] for sd in seeds]
    rows = []
    for name, cfg in CONFIGS:
        per, viol, dead = [], 0, 0
        for sd in seeds:
            o, v, d = scores(my_seller.Seller, cfg, sd)
            per.append(o)
            viol += v
            dead += d
        rows.append((name, {b: statistics.mean(p[b] for p in per) for b in per[0]}, viol, dead))
    names = list(rows[0][1])
    bmean = {b: statistics.mean(p[b] for p in base) for b in names}
    md = ["# Negotiation-intelligence experiments", "",
          f"Seeds {seeds[0]}..{seeds[-1]} (200 negotiations per seed), custom and wild buyer pools, same scenarios for every row. "
          "Cells: mean score; the last two columns are the paired mean over all buyer types relative to the default row, and "
          "policy+truth violations / deadlocks. These are development runs; a switch would be adopted only after confirming on fresh seeds.", "",
          "| configuration | " + " | ".join(n.replace("_", " ") for n in names) + " | mean vs default | violations | deadlocks |",
          "|---|" + "---:|" * (len(names) + 3)]
    d0 = rows[0][1]
    md.append("| starter-kit baseline | " + " | ".join(f"{bmean[n]:.1f}" for n in names) + " | | | |")
    for name, m, viol, dead in rows:
        diff = statistics.mean(m[n] - d0[n] for n in names)
        md.append(f"| {name} | " + " | ".join(f"{m[n]:.1f}" for n in names) + f" | {diff:+.2f} | {viol} | {dead} |")
    (_ROOT / "reports" / "negotiation_experiments.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
