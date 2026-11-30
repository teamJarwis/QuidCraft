"""LiveOpponentCalibrationEngine: fit, validate and embed.      python research/v523/live_calibration.py

Input: every recorded LIVE run in reports/live_*/ that model_arena.py would count (real network, 0 fallback turns,
current-or-earlier seller). Each seller offer becomes one event, labelled by the buyer's actual next move.

Per model family, and pooled:
  1. split by NEGOTIATION (stable hash of run + seller + id): 60% TRAIN, 20% CALIBRATION, 20% HOLDOUT;
  2. fit a Platt recalibration of the bot-trained model, p_live = sigmoid(a + b*logit(p_bot)) (L2-shrunk toward the
     identity a=0, b=1 so tiny samples cannot overfit), on TRAIN; choose the shrinkage on CALIBRATION;
  3. score once on HOLDOUT: Brier skill vs the family's TRAIN base rate, with a bootstrap CI over negotiations;
  4. status = 'calibrated' only if HOLDOUT has >= MIN_EVENTS events, >= MIN_POS positive labels, and skill > 0
     with the lower CI bound > -0.05; otherwise 'fallback' (the bot model is reported, flagged).
Distribution shift: population stability index (PSI) per feature between bot TRAIN events and live events, and the
calibration-in-the-large gap (mean predicted vs observed). Writes reports/live_calibration.md and LIVE_CAL in
research/opponent_model.py. Never changes a price or a stopping decision."""
import hashlib, json, math, random, re, statistics, sys
from pathlib import Path
from common import *
import my_seller as M
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import opponent_model as OM
import model_arena as MA
from train_oi import live_events, collect, metrics

MIN_EVENTS, MIN_POS = 60, 8
FEATS = ("gap", "gap_w", "r", "stagnant", "n_bids", "open_vs_floor", "flat")


def split(nid):
    h = int(hashlib.sha256(nid.encode()).hexdigest(), 16) % 10
    return "train" if h < 6 else ("cal" if h < 8 else "holdout")


def logit(p):
    p = min(0.999, max(0.001, p))
    return math.log(p / (1 - p))


def fit_platt(x, y, lam):
    a, b = 0.0, 1.0
    for _ in range(200):
        ga = gb = haa = hab = hbb = 0.0
        for xi, yi in zip(x, y):
            p = 1 / (1 + math.exp(-(a + b * xi)))
            w = p * (1 - p)
            ga += p - yi; gb += (p - yi) * xi
            haa += w; hab += w * xi; hbb += w * xi * xi
        ga += lam * a; gb += lam * (b - 1); haa += lam; hbb += lam
        det = haa * hbb - hab * hab
        if abs(det) < 1e-12:
            break
        da, db = (hbb * ga - hab * gb) / det, (haa * gb - hab * ga) / det
        a, b = a - da, b - db
        if abs(da) + abs(db) < 1e-9:
            break
    return [round(a, 5), round(b, 5)]


def brier(p, y):
    return sum((a - b) ** 2 for a, b in zip(p, y)) / len(y) if y else float("nan")


def psi(ref, cur, bins=8):
    if not ref or not cur:
        return float("nan")
    qs = sorted(ref)
    edges = [qs[int(i * (len(qs) - 1) / bins)] for i in range(1, bins)]
    def dist(xs):
        c = [0] * bins
        for x in xs:
            c[sum(x > e for e in edges)] += 1
        return [(n + 0.5) / (len(xs) + 0.5 * bins) for n in c]
    a, b = dist(ref), dist(cur)
    return sum((y - x) * math.log(y / x) for x, y in zip(a, b))


def evaluate(rows, target, base_rate, ab):
    rec = lambda p: OM.LiveOpponentCalibrationEngine._recal(p, ab)
    y = [r["_" + target] for r in rows]
    pb = [r["_p_" + target] for r in rows]
    pl = [rec(p) for p in pb]
    ref = sum((base_rate - t) ** 2 for t in y) / len(y)
    sk = lambda p: 1 - brier(p, y) / ref if ref else float("nan")
    by = {}
    for r, a, b in zip(rows, pl, pb):
        by.setdefault(r["_nid"], []).append((r["_" + target], a, b))
    keys = list(by)
    rng = random.Random(9)
    boots = []
    for _ in range(1000):
        pick = [x for k in rng.choices(keys, k=len(keys)) for x in by[k]]
        yy = [t for t, _, _ in pick]
        rr = sum((base_rate - t) ** 2 for t in yy) / len(yy)
        if rr:
            boots.append(1 - sum((a - t) ** 2 for t, a, _ in pick) / len(yy) / rr)
    boots.sort()
    lo, hi = (boots[int(.025 * len(boots))], boots[int(.975 * len(boots)) - 1]) if boots else (float("nan"),) * 2
    return {"n": len(y), "pos": sum(y), "observed": sum(y) / len(y), "mean_bot": statistics.mean(pb), "mean_live": statistics.mean(pl),
            "skill_bot": sk(pb), "skill_live": sk(pl), "lo": lo, "hi": hi}


def main():
    oi = OM.OpponentIntelligence()
    raw = live_events()
    import live_runs
    runs = {r.name: MA.run_meta(r) for r in live_runs.run_dirs()}
    rows = []
    for r in raw:
        meta = runs.get(r["_run"], {})
        if meta.get("transport") != "https" or meta.get("fallbacks") not in (0,) or r["_run"] in MA.BEFORE_FIX:
            continue
        r["_family_name"] = MA.family(meta.get("model"))
        r["_p_acc"], r["_p_exit"] = oi._p("acc", r), oi._p("exit", r)
        r["_split"] = split(r["_nid"])
        rows.append(r)
    fams = sorted({r["_family_name"] for r in rows})
    table = {"families": {}, "pooled": None, "ranges": {}}
    md = ["# Live opponent calibration", "",
          "`python research/v523/live_calibration.py`. Live LLM-buyer runs only (real network, 0 fallback turns, recorded "
          "after the LLM-buyer fix), split by negotiation 60/20/20 into train, calibration and holdout. Platt "
          "recalibration of the bot-trained model, shrunk toward no change. A family is marked *calibrated* only if its "
          f"holdout has at least {MIN_EVENTS} events and {MIN_POS} positive labels and its Brier skill is positive "
          "(lower 95% bound above -0.05); otherwise *fallback*. **Advisory only**: no price or stopping decision reads it.", "",
          f"Live offer events available: {len(rows)} from {len({r['_nid'] for r in rows})} negotiations, families: "
          + (", ".join(fams) or "none") + ".", ""]
    for name, sub in [(f, [r for r in rows if r["_family_name"] == f]) for f in fams] + ([("pooled", rows)] if len(fams) > 1 else []):
        tr = [r for r in sub if r["_split"] == "train"]
        ca = [r for r in sub if r["_split"] == "cal"]
        ho = [r for r in sub if r["_split"] == "holdout"]
        entry = {"name": name, "events": {"train": len(tr), "cal": len(ca), "holdout": len(ho)}}
        fit = tr + ca
        entry["ranges"] = {k: [round(min(r[k] for r in fit) - 1e-9, 4), round(max(r[k] for r in fit) + 1e-9, 4)]
                           for k in FEATS} if fit else {}
        md += [f"## {name}", "", f"Events: train {len(tr)}, calibration {len(ca)}, holdout {len(ho)}.", "",
               "| target | holdout events (positives) | observed | bot model mean | recalibrated mean | Brier skill, bot model | Brier skill, recalibrated [95% CI] | status |",
               "|---|---|---|---|---|---|---|---|"]
        for target, key in (("acc", "accept"), ("exit", "exit")):
            if not tr or not ho:
                entry[key] = {"status": "fallback", "reason": "no data"}
                md.append(f"| {key} | 0 | - | - | - | - | - | fallback (no data) |")
                continue
            base = statistics.mean(r["_" + target] for r in tr)
            x = lambda rs: [logit(r["_p_" + target]) for r in rs]
            y = lambda rs: [r["_" + target] for r in rs]
            best = None
            for lam in (0.3, 1, 3, 10, 30):
                ab = fit_platt(x(tr), y(tr), lam)
                c = brier([OM.LiveOpponentCalibrationEngine._recal(r["_p_" + target], ab) for r in ca], y(ca)) if ca else 0
                if best is None or c < best[0]:
                    best = (c, lam, ab)
            ab = fit_platt(x(tr + ca), y(tr + ca), best[1])
            ev = evaluate(ho, target, base, ab)
            ok = ev["n"] >= MIN_EVENTS and ev["pos"] >= MIN_POS and ev["skill_live"] > 0 and ev["lo"] > -0.05
            why = "" if ok else ("too few holdout events" if ev["n"] < MIN_EVENTS else
                                 "too few positive labels" if ev["pos"] < MIN_POS else "no positive skill")
            entry[key] = {"ab": ab, "lambda": best[1], "status": "calibrated" if ok else "fallback", "holdout": ev, "reason": why,
                          "gate": {"n": ev["n"], "pos": ev["pos"], "skill": round(ev["skill_live"], 4), "lo": round(ev["lo"], 4)}}
            md.append(f"| {key} | {ev['n']} ({ev['pos']}) | {ev['observed']:.3f} | {ev['mean_bot']:.3f} | {ev['mean_live']:.3f} | "
                      f"{ev['skill_bot']:+.3f} | {ev['skill_live']:+.3f} [{ev['lo']:+.3f}, {ev['hi']:+.3f}] | "
                      f"**{entry[key]['status']}**{' (' + why + ')' if why else ''} |")
        md.append("")
        if name == "pooled" or len(fams) == 1:
            table["pooled"] = entry
        if name != "pooled":
            table["families"][name] = entry
    bot = collect(TRAIN[:2], 0.0, "bot reference")
    md += ["## Distribution shift: bot training data vs live buyers", "",
           "PSI per feature (below 0.1: stable; 0.1-0.25: moderate shift; above 0.25: major shift).", "",
           "| feature | PSI | bot mean | live mean |", "|---|---|---|---|"]
    for k in FEATS:
        a, b = [r[k] for r in bot], [r[k] for r in rows]
        v = psi(a, b)
        md.append(f"| `{k}` | {v:.2f}{' (major)' if v > 0.25 else ' (moderate)' if v > 0.1 else ''} | "
                  f"{statistics.mean(a):.3f} | {statistics.mean(b) if b else float('nan'):.3f} |")
        if b:
            qs = sorted(b)
            table["ranges"][k] = [round(qs[0] - 1e-9, 4), round(qs[-1] + 1e-9, 4)]
    md += ["", "At run time a negotiation whose features fall outside the live training range is reported with "
           "`in_range: false` and the fallback probability.", "",
           "## What this means", "",
           "Live data is the limiting factor. Every family with too few holdout events or positive labels stays in "
           "fallback until more live runs exist (`llm\\run_model_arena.bat MODEL`); re-run this script after each run. "
           "Until a family is calibrated AND a decision using it improves untouched live runs, it remains advisory.",
           "",
           "## How the seller uses this (v5.24)", "",
           "- **Model-specific:** each family has its own map and its own feature ranges; a family with no map gets no "
           "calibration (it never borrows the pooled or another family's map).",
           "- **Shift fallback:** a negotiation outside its family's live training range falls back to the deterministic "
           "strategy, and the drifted features are reported.",
           "- **Gates re-checked at run time** from the stored holdout numbers: >= 60 events, >= 8 positives, positive "
           "Brier skill, lower bound above -0.05.",
           "- **Activation** is a separate, per-family decision from `research/v523/oi_activation.py` (untouched live "
           "runs only). Even when active, the model only chooses between options FinancialEngine and PolicyGuard "
           "have already made legal."]
    Path("reports/live_calibration.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    target = Path(__file__).resolve().parents[1] / "opponent_model.py"
    src = target.read_text(encoding="utf-8")
    slim = json.loads(json.dumps(table, default=float))
    for e in list(slim["families"].values()) + ([slim["pooled"]] if slim["pooled"] else []):
        for key in ("accept", "exit"):
            if isinstance(e.get(key), dict):
                e[key] = {k: v for k, v in e[key].items() if k in ("ab", "status", "gate")}
    slim["activation"] = (OM.LIVE_CAL or {}).get("activation", {})
    block = "# --- LIVE_CAL BEGIN (generated; do not hand-edit) ---\nLIVE_CAL = " + json.dumps(slim, sort_keys=True) + "\n# --- LIVE_CAL END ---"
    src = re.sub(r"# --- LIVE_CAL BEGIN.*?# --- LIVE_CAL END ---", lambda _: block, src, flags=re.S)
    target.write_text(src, encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
