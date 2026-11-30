"""Opponent-intelligence ACTIVATION decision.      python research/v523/oi_activation.py [--sim SPLIT]

Three sellers (research/v523/oi_arms.py): 1 deterministic, 2 + calibrated opponent intelligence, 3 + calibrated
opponent intelligence and adaptive opening.

  * Live evidence (the only thing that can activate the model): every reports/live_activation_*/ run made by
    llm\\run_activation_arena.bat MODEL - real network, 0 buyer fallback turns, all three arms on the same scenarios.
    For each model family: paired difference arm 2 - arm 1 and arm 3 - arm 1 (per negotiation, bootstrap 95% CI).
  * Decision, per family: ACTIVE only if (a) its live calibration passed every gate (>= 60 holdout events, >= 8
    positives, positive Brier skill, lower bound > -0.05) AND (b) arm 2 beats arm 1 on untouched live runs with the
    lower 95% bound above 0 AND (c) arm 2 has no more violations or deadlocks than arm 1. Otherwise INACTIVE: the
    deterministic strategy decides and the model stays advisory.
  * --sim SPLIT also runs the three arms against simulated buyers on that seed split, as a sanity pre-check that is
    reported but can never activate anything (bots are not live buyers).
Writes reports/oi_activation.md and LIVE_CAL["activation"] in research/opponent_model.py."""
import json, re, statistics, sys
from pathlib import Path
from common import *
import my_seller as M
import opponent_model as OM
import model_arena as MA
import oi_arms as OA

ARM_LABELS = {"deterministic": "engine deterministic", "calibrated_oi": "engine calibrated_oi",
              "calibrated_oi_opening": "engine calibrated_oi_opening"}


def live_runs():
    out = {}
    for run in sorted(Path("reports").glob("live_activation_*")):
        if not (run / "transcripts.jsonl").exists():
            continue
        meta = MA.run_meta(run)
        rows = MA.load(run)
        arms = {k: [r for r in rows if r["seller"] == lbl] for k, lbl in ARM_LABELS.items()}
        out.setdefault(MA.family(meta.get("model")), []).append({"run": run.name, "meta": meta, "arms": arms})
    return out


def counts(rows):
    return (sum(r["result"]["policy_violations"] + r["result"]["truth_violations"] for r in rows),
            sum(bool(r["result"]["deadlock"]) for r in rows))


def decide(family, runs, cal):
    entry = (cal.get("families") or {}).get(family) or {}
    gates = all(OM.LiveOpponentCalibrationEngine.gate_ok(entry.get(k)) for k in ("accept", "exit"))
    valid = [r for r in runs if r["meta"].get("transport") == "https" and r["meta"].get("fallbacks") == 0
             and all(r["arms"][k] for k in ARM_LABELS)]
    a1 = [x for r in valid for x in r["arms"]["deterministic"]]
    a2 = [x for r in valid for x in r["arms"]["calibrated_oi"]]
    a3 = [x for r in valid for x in r["arms"]["calibrated_oi_opening"]]
    p2, p3 = (MA.paired(a2, a1), MA.paired(a3, a1)) if a1 else (None, None)
    v1, d1 = counts(a1)
    v2, d2 = counts(a2)
    why = []
    if not gates:
        why.append("live calibration has not passed the gates")
    if not valid:
        why.append("no valid untouched live activation run (real network, 0 fallbacks, all three arms)")
    elif not p2 or p2["lo"] <= 0:
        why.append("calibrated opponent intelligence did not beat the deterministic seller (lower 95% bound not above 0)")
    if valid and (v2 > v1 or d2 > d1):
        why.append("more violations or deadlocks than the deterministic seller")
    return {"decision": "active" if not why else "inactive", "reason": "; ".join(why) or "all conditions met",
            "runs": [r["run"] for r in valid], "n": len(a1), "gain_oi": p2, "gain_oi_opening": p3,
            "violations": [v1, v2], "deadlocks": [d1, d2], "gates_passed": gates}


def sim_precheck(split):
    seeds = {"DEV": DEV, "HOLDOUT": HOLDOUT, "FINAL": FINAL}[split]
    pool = dict(LL.BUYERS)
    sc = scenarios(pool, seeds, 100)
    res = {k: E.run(cls, sc, pool, store, policy, 1)[0] for k, cls in OA.ARMS.items()}
    rows = []
    for k in ("calibrated_oi", "calibrated_oi_opening"):
        m, lo, hi, _p = paired_ci(res[k], res["deterministic"])
        rows.append((k, mean_score(res[k]), m, lo, hi))
    return mean_score(res["deterministic"]), rows, len(sc)


def fmt(p):
    return "-" if not p else f"{p['mean']:+.1f} [{p['lo']:+.1f}, {p['hi']:+.1f}] (n {p['n']})"


def main():
    sim = sys.argv[sys.argv.index("--sim") + 1] if "--sim" in sys.argv else None
    cal = OM.LIVE_CAL or {}
    fams = sorted(set((cal.get("families") or {})) | set(live_runs()) | {"OpenAI gpt-oss", "Alibaba Qwen", "SDAIA ALLaM"})
    runs = live_runs()
    decisions = {f: decide(f, runs.get(f, []), cal) for f in fams}
    md = ["# Opponent intelligence: activation decision", "",
          "`python research/v523/oi_activation.py`. Arms: **1** deterministic seller, **2** + calibrated opponent "
          "intelligence, **3** + calibrated opponent intelligence and adaptive opening (`research/v523/oi_arms.py`). "
          "A family is **active** only if its live calibration passed every gate, arm 2 beat arm 1 on untouched live runs "
          "(lower 95% bound above 0), and arm 2 added no violations or deadlocks. Live runs: "
          "`llm\\run_activation_arena.bat MODEL`. The model never sets a price: FinancialEngine prices every line and "
          "PolicyGuard checks every offer in all three arms.", "",
          "| model family | live negotiations per arm | arm 2 - arm 1 [95% CI] | arm 3 - arm 1 [95% CI] | violations (1/2) | deadlocks (1/2) | decision | reason |",
          "|---|---:|---|---|---|---|---|---|"]
    for f, d in decisions.items():
        md.append(f"| {f} | {d['n']} | {fmt(d['gain_oi'])} | {fmt(d['gain_oi_opening'])} | {d['violations'][0]}/{d['violations'][1]} | "
                  f"{d['deadlocks'][0]}/{d['deadlocks'][1]} | **{d['decision']}** | {d['reason']} |")
    if sim:
        base, rows, n = sim_precheck(sim)
        md += ["", f"## Simulated pre-check ({sim} seeds, LLM-like bots, {n} negotiations per arm)", "",
               "Reported for context only: bots are not live buyers, so this can never activate the model.", "",
               f"Arm 1 deterministic: {base:.1f}", "", "| arm | score | paired vs arm 1 [95% CI] |", "|---|---:|---|"]
        md += [f"| {k} | {s:.1f} | {m:+.1f} [{lo:+.1f}, {hi:+.1f}] |" for k, s, m, lo, hi in rows]
    md += ["", "Until a family is active, every opponent-intelligence decision for its buyers falls back to the "
           "deterministic strategy (`Seller._decision_oi`); the model stays advisory on the owner's dashboard."]
    Path("reports/oi_activation.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    table = json.loads(json.dumps(cal))
    table["activation"] = {f: {"decision": d["decision"]} for f, d in decisions.items()}
    src = Path("research/opponent_model.py").read_text(encoding="utf-8")
    block = "# --- LIVE_CAL BEGIN (generated; do not hand-edit) ---\nLIVE_CAL = " + json.dumps(table, sort_keys=True) + "\n# --- LIVE_CAL END ---"
    src = re.sub(r"# --- LIVE_CAL BEGIN.*?# --- LIVE_CAL END ---", lambda _: block, src, flags=re.S)
    Path("research/opponent_model.py").write_text(src, encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
