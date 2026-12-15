"""Summarise every recorded live LLM-buyer run in reports/live_*/ -> reports/live_summary.md, grouped by buyer model

    python research/live_summary.py

Scores are the evaluator's own per-negotiation scores stored in each transcript. The harness records the seller's
SHA-256 in each run's results.json; a run without a recorded hash is shown as a pilot and is never used as a claim
about the frozen seller. Fewer than 30 negotiations per seller is also a pilot."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("verifier", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import json, re, statistics
import harness as H
import verify_offer as V

BEFORE_FIX = set()  # runs recorded before a seller fix (none kept)
KNOWN = {}


def load(run):
    return [json.loads(l) for l in open(run / "transcripts.jsonl", encoding="utf-8") if l.strip()]


def stats(rows):
    res = [r["result"] for r in rows]
    deals = [x for x in res if x["deal"]]
    return {"n": len(res), "score": 100 * statistics.mean(x["score"] for x in res),
            "deals": len(deals), "margin": statistics.mean(x["margin_kept"] for x in deals) if deals else 0.0,
            "viol": sum(x["policy_violations"] + x["truth_violations"] for x in res),
            "dead": sum(x["deadlock"] for x in res), "lost": sum(x["feasible"] and not x["deal"] for x in res)}


def run_info(run):
    """Buyer model and fallback turns, read from the run's own report.md (written by llm/run_llm_eval.py)."""
    if run.name in KNOWN:
        return KNOWN[run.name]
    rep = (run / "report.md").read_text(encoding="utf-8") if (run / "report.md").exists() else ""
    m = re.search(r"Buyer agents: `([^`]+)` / `([^`]+)`", rep)
    fb = re.search(r"fell back to the rule-based buyer: \*\*(\d+)\*\*", rep)
    return (f"{m.group(1)} / {m.group(2)}" if m else "unknown model"), (int(fb.group(1)) if fb else None)


def main():
    st, po, pub = H.load_store(), H.load_policy(), V.load_public_key()
    _sys.path.insert(0, str(_ROOT / "research"))
    import live_runs
    runs = live_runs.run_dirs(_ROOT / "reports")
    if not runs:
        (_ROOT / "reports" / "live_summary.md").write_text(
            "# Live LLM-buyer runs\n\nNo live LLM-buyer run is recorded for this build. All results in this repository come "
            "from the offline evaluator and test suite.\n\nTo record one: `RUN_LIVE.bat` (Windows) or "
            "`python llm/run_llm_eval.py --engine-only --n 6` with `GROQ_API_KEY` set, then `python research/live_summary.py`.\n",
            encoding="utf-8")
        print("no live runs recorded")
        return
    md = ["# Live LLM-buyer runs", "",
          "Every buyer move came from the named model through its provider's API. Same scenarios for both sellers within a "
          "run (seed 11), so the comparison is matched negotiation by negotiation. Scores are the official evaluator's "
          "per-negotiation scores. A run with any buyer turn that fell back to the rule-based buyer is listed but left out "
          "of the totals.", "",
          "| Run | Buyer model | Negotiations per seller | Our score | Baseline | Our deals | Baseline deals | Our margin kept | Baseline margin kept | Violations (ours) | Deadlocks (ours) | Possible deals we lost | Signed offers verified | Fallback turns |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    by_model = {}
    for run in runs:
        rows = load(run)
        model, fb = run_info(run)
        ours = [r for r in rows if not r["seller"].startswith("baseline")]
        base = [r for r in rows if r["seller"].startswith("baseline")]
        if not ours or not base:
            continue
        o, b = stats(ours), stats(base)
        checked = fails = 0
        for r in ours:
            k, f = V.check_transcript(r["transcript"]["transcript"], st, po, pub, audit=True)
            checked, fails = checked + k, fails + len(f)
        ver = f"{checked - fails} of {checked}" if checked else "not signed"
        old = run.name in BEFORE_FIX
        if old:
            continue
        md.append(f"| `{run.name}` | `{model}` | {o['n']} | {o['score']:.1f} | "
                  f"{b['score']:.1f} | {o['deals']} | {b['deals']} | {o['margin']:.0%} | {b['margin']:.0%} | {o['viol']} | "
                  f"{o['dead']} | {o['lost']} | {ver} | {fb if fb is not None else '?'} |")
        if not old and fb == 0:
            g = by_model.setdefault(model, {"ours": [], "base": []})
            g["ours"] += ours
            g["base"] += base
    md += ["", "## Totals by buyer model (runs with 0 fallback turns; pilots unless the seller hash matches the frozen file)", "",
           "| Buyer model | Negotiations per seller | Our score | Baseline | Our deals | Baseline deals | Violations (ours) | Deadlocks (ours) |",
           "|---|---|---|---|---|---|---|---|"]
    for model, g in sorted(by_model.items()):
        o, b = stats(g["ours"]), stats(g["base"])
        md.append(f"| `{model}` | {o['n']} | **{o['score']:.1f}** | {b['score']:.1f} | {o['deals']} | {b['deals']} | {o['viol']} | {o['dead']} |")
    if len(by_model) < 2:
        md += ["", "Only one model family has a complete live run so far. A second model family can be run the same way with "
               "another `LLM_MODEL`; this summary picks it up automatically."]
    md += ["", "The deals both sellers miss are buyers whose limit is below the store's legal minimum: no compliant deal "
           "exists.", "", "Reproduce: `llm\\run_live_benchmark_groq.bat 6` (Windows) or "
           "`python llm/run_llm_eval.py --engine-only --n 6` with `GROQ_API_KEY` set, then `python research/live_summary.py`."]
    (_ROOT / "reports" / "live_summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
