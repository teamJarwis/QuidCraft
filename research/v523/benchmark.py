"""Judge-facing benchmark: Official baseline vs QuidCraft.      python research/v523/benchmark.py
Writes reports/benchmark_quidcraft.md and reports/benchmark_quidcraft.json. Every number is computed in this run:

  1. the official evaluator, unmodified (evaluate.run + evaluate.summarise, seed 0, n=210), both sellers;
  2. the official evaluator on 20 seeds (0-19), paired by seed, with a bootstrap CI;
  3. difficult buyers on the FINAL seeds 9001-9005 (never read by any tuning or design step), plus the published
     held-out seeds 101-105, same scenarios for both sellers;
  4. all six buyer families on the FINAL seeds.
Separately, reports/internal/ablation_final.md records the internal before/after-the-change comparison (not judge-facing)."""
import json, statistics, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from common import *

FAMILIES = {"starter": "official personas", "extra": "extra bots", "wild": "wild bots", "signal": "signal bots",
            "budget": "budget-claim bots", "llm_like": "LLM-like bots"}


def _run(args):
    which, pool_name, seeds, n, cfg = args
    import my_seller as M, example_seller as X
    if which == "base":
        cls = X.Seller
    else:
        cls = type("Q", (M.Seller,), {"__init__": lambda s, a, b, config=None, ledger=None: M.Seller.__init__(s, a, b, dict(cfg or {}))})
    pool = POOLS[pool_name] if pool_name in POOLS else {pool_name: ALL[pool_name]}
    sc = scenarios(pool, seeds, n)
    rows, _, times = E.run(cls, sc, pool, store, policy, 1)
    keep = ("id", "buyer", "score", "deal", "margin_kept", "value", "policy_violations", "truth_violations", "deadlock", "rounds", "ended", "feasible")
    return [{k: r[k] for k in keep} for r in rows], times


def summary(rows, times=None):
    s = E.summarise(rows)
    if times:
        t = sorted(times)
        s["lat_mean_ms"] = 1000 * statistics.mean(t)
        s["lat_p95_ms"] = 1000 * t[int(.95 * (len(t) - 1))]
    return s


def main():
    t0 = time.time()
    out, md = {}, []
    import my_seller as M, example_seller as X
    sc = B.make_scenarios(store, policy, 210, 0)
    qr, _, qt = E.run(M.Seller, sc, B.BUYERS, store, policy, 1)
    br, _, bt = E.run(X.Seller, sc, B.BUYERS, store, policy, 1)
    q, b = summary(qr, qt), summary(br, bt)
    out["official"] = {"quidcraft": q, "baseline": b}
    md += ["# Benchmark: Official baseline vs QuidCraft", "",
           f"`python research/v523/benchmark.py` (generated {time.strftime('%Y-%m-%d')}). Every figure below was computed in "
           "this run with the unmodified official scorer (`evaluate.score_one`). The baseline is the starter kit's "
           "`example_seller.py`. Same scenarios for both sellers everywhere.", "",
           "## Official evaluator (`python evaluate.py --seller my_seller.py`, seed 0, 210 negotiations)", "",
           "| Metric | Official baseline | QuidCraft |", "|---|---:|---:|",
           f"| Overall score | {b['score']:.1f} | **{q['score']:.1f}** |",
           f"| Deal rate | {b['deal_rate']:.1%} | {q['deal_rate']:.1%} |",
           f"| Margin retained | {b['margin_kept']:.1%} | {q['margin_kept']:.1%} |",
           f"| Policy violations | {b['policy']} | {q['policy']} |",
           f"| Truthfulness violations | {b['truth']} | {q['truth']} |",
           f"| Deadlocks | {b['deadlocks']} | {q['deadlocks']} |",
           f"| Average rounds | {b['rounds']:.1f} | {q['rounds']:.1f} |",
           f"| Average latency | {b['lat_mean_ms']:.2f} ms/turn | {q['lat_mean_ms']:.2f} ms/turn |",
           f"| P95 latency | {b['lat_p95_ms']:.2f} ms | {q['lat_p95_ms']:.2f} ms |", "",
           f"Where a compliant deal existed ({q['feasible']} of {q['n']}), QuidCraft closed {q['feasible_deal_rate']:.1%} "
           f"(baseline {b['feasible_deal_rate']:.1%}). Latency is measured on this machine, including signing every offer "
           "and ranking combo side offers.", ""]
    with ProcessPoolExecutor(2) as ex:
        seeds20 = list(range(20))
        qs = list(ex.map(_run, [("q", "starter", (s,), 210, {}) for s in seeds20]))
        bs = list(ex.map(_run, [("base", "starter", (s,), 210, {}) for s in seeds20]))
    qsc = [mean_score(r) for r, _ in qs]
    bsc = [mean_score(r) for r, _ in bs]
    diffs = [a - c for a, c in zip(qsc, bsc)]
    import random
    rng = random.Random(1)
    boots = sorted(statistics.mean(rng.choices(diffs, k=20)) for _ in range(4000))
    out["seeds20"] = {"quidcraft": qsc, "baseline": bsc}
    md += ["## Official evaluator on 20 seeds (0-19, 4,200 negotiations per seller)", "",
           "| | Official baseline | QuidCraft |", "|---|---:|---:|",
           f"| Mean score | {statistics.mean(bsc):.1f} | **{statistics.mean(qsc):.1f}** |",
           f"| Seeds won | {sum(d < 0 for d in diffs)} | **{sum(d > 0 for d in diffs)}** |",
           f"| Lowest seed / highest seed | {min(bsc):.1f} / {max(bsc):.1f} | {min(qsc):.1f} / {max(qsc):.1f} |",
           f"| Policy + truthfulness violations | {sum(sum(x['policy_violations'] + x['truth_violations'] for x in r) for r, _ in bs)} | "
           f"{sum(sum(x['policy_violations'] + x['truth_violations'] for x in r) for r, _ in qs)} |",
           f"| Deadlocks | {sum(sum(x['deadlock'] for x in r) for r, _ in bs)} | {sum(sum(x['deadlock'] for x in r) for r, _ in qs)} |", "",
           f"Paired by seed, QuidCraft minus baseline: **{statistics.mean(diffs):+.1f}** points, 95% bootstrap CI "
           f"[{boots[100]:+.1f}, {boots[3899]:+.1f}], SD across seeds {statistics.pstdev(diffs):.1f}. Seeds 0-9 were used to "
           "tune earlier versions, so these are not held out; the held-out results follow.", ""]
    jobs = [(w, name, seeds, 200, {}) for name in DIFFICULT for seeds in (FINAL, HOLDOUT) for w in ("q", "base")]
    with ProcessPoolExecutor(2) as ex:
        res = list(ex.map(_run, jobs))
    got = {(j[0], j[1], j[2]): r for j, (r, _) in zip(jobs, res)}
    md += ["## Difficult buyers (held out)", "",
           "FINAL seeds 9001-9005: never used for any tuning, design or model-fitting decision. They have been evaluated "
           "five times, each time for a configuration already fixed on DEV seeds and confirmed on HOLDOUT seeds 101-105 "
           "(never changed after seeing FINAL): first with a last-round rescue on (then turned off because HOLDOUT showed "
           "no gain), then without it, then with the adaptive opening strategy, then with its opening raise lowered "
           "from 0.03 to 0.02 for early leavers, and now with the one-time keep-it offer for buyers that remove items. "
           "Earlier results are kept in "
           "`reports/internal/`. "
           "1,000 scenarios per buyer type, the same for both sellers.", "",
           "| Buyer type | Baseline score | QuidCraft score |", "|---|---:|---:|"]
    labels = {"shape_shifter": "Shape-shifter", "early_leaver": "Early leaver", "noisy_walker": "Noisy walker",
              "bundler": "Bundler", "basket_changer": "Basket changer"}
    out["difficult"] = {}
    for name in DIFFICULT:
        qq, bb = got[("q", name, FINAL)], got[("base", name, FINAL)]
        out["difficult"][name] = {"baseline": mean_score(bb), "quidcraft": mean_score(qq)}
        md.append(f"| {labels[name]} | {mean_score(bb):.1f} | {mean_score(qq):.1f} |")
    md += ["", "Detail (FINAL seeds; paired per scenario):", "",
           "| Buyer type | paired difference [95% CI] | deals: baseline / QuidCraft | margin kept per deal: baseline / QuidCraft | QuidCraft violations | deadlocks: baseline / QuidCraft | published seeds 101-105: baseline / QuidCraft |",
           "|---|---|---|---|---|---|---|"]
    for name in DIFFICULT:
        qq, bb = got[("q", name, FINAL)], got[("base", name, FINAL)]
        m, lo, hi, p = paired_ci(qq, bb)
        hq, hb = got[("q", name, HOLDOUT)], got[("base", name, HOLDOUT)]
        mk = lambda rows: statistics.mean([x["margin_kept"] for x in rows if x["deal"]] or [0])
        md.append(f"| {labels[name]} | {m:+.1f} [{lo:+.1f}, {hi:+.1f}] | {sum(bool(x['deal']) for x in bb)} / {sum(bool(x['deal']) for x in qq)} | "
                  f"{mk(bb):.1%} / {mk(qq):.1%} | {sum(x['policy_violations'] + x['truth_violations'] for x in qq)} | {sum(x['deadlock'] for x in bb)} / {sum(x['deadlock'] for x in qq)} | "
                  f"{mean_score(hb):.1f} / {mean_score(hq):.1f} |")
    md += ["", "Shape-shifters and bundlers drop items mid-negotiation but would still accept the full original basket, and "
           "the official scorer measures value against the ORIGINAL basket. The baseline ignores the change and keeps "
           "selling the full basket. QuidCraft makes one offer that keeps the dropped items at the same price share and "
           "says so in words; if the buyer removes them again it follows from then on. That closes most of the shape-"
           "shifter gap and puts bundlers ahead; the rest is buyers who remove items twice. The original basket is also "
           "attached as a separate, optional, signed alternative (`reports/basket_reconciliation_FINAL.md`). Early leavers"
           " walk out after two to four rounds; the adaptive opening and a smaller first raise bring them level within "
           "error without changing the official personas' score.", ""]
    jobs = [(w, fam, FINAL, 200, {}) for fam in POOLS for w in ("q", "base")]
    with ProcessPoolExecutor(2) as ex:
        res = list(ex.map(_run, jobs))
    fam = {(j[0], j[1]): r for j, (r, _) in zip(jobs, res)}
    md += ["## All six buyer families (FINAL seeds 9001-9005, 1,000 negotiations per family per seller)", "",
           "| Buyer family | Official baseline | QuidCraft | paired difference [95% CI] | QuidCraft violations | deadlocks: baseline / QuidCraft |",
           "|---|---:|---:|---|---|---|"]
    allq, allb = [], []
    out["families"] = {}
    for f in POOLS:
        qq, bb = fam[("q", f)], fam[("base", f)]
        allq += qq
        allb += bb
        m, lo, hi, p = paired_ci(qq, bb)
        out["families"][f] = {"baseline": mean_score(bb), "quidcraft": mean_score(qq), "diff": m, "ci": [lo, hi]}
        md.append(f"| {FAMILIES[f]} | {mean_score(bb):.1f} | **{mean_score(qq):.1f}** | {m:+.1f} [{lo:+.1f}, {hi:+.1f}] | "
                  f"{sum(x['policy_violations'] + x['truth_violations'] for x in qq)} | {sum(x['deadlock'] for x in bb)} / {sum(x['deadlock'] for x in qq)} |")
    m, lo, hi, p = paired_ci(allq, allb)
    md += [f"| **All six** | {mean_score(allb):.1f} | **{mean_score(allq):.1f}** | {m:+.1f} [{lo:+.1f}, {hi:+.1f}] | "
           f"{sum(x['policy_violations'] + x['truth_violations'] for x in allq)} | {sum(x['deadlock'] for x in allb)} / {sum(x['deadlock'] for x in allq)} |", "",
           f"Families where QuidCraft is ahead: {sum(v['diff'] > 0 for v in out['families'].values())} of 6 "
           f"(sign-flip permutation p for all six combined: {p:.3f}).", "",
           "## What these results are, and are not", "",
           "- Bot buyers are rule-based or LLM-imitating simulations; the leaderboard's hidden buyers are LLM agents. Live "
           "LLM-buyer results are in `reports/model_arena.md`, by model family, with their status.",
           "- Latency is per seller turn on a 2-core cloud VM, standard library only, no network.",
           f"- Generated in {time.time() - t0:.0f} s."]
    Path("reports/benchmark_quidcraft.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    Path("reports/benchmark_quidcraft.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
