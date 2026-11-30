"""Statistical evidence from live LLM-buyer runs, with the gates a strict reader would apply.

    python research/live_evidence.py          -> reports/live_evidence.md, reports/live_evidence.json

Reads every folder reports/live*/ that holds a results.json written by llm/run_llm_eval.py (those record the seller's SHA-256,
the buyer model and the count of buyer turns that fell back to the scripted buyer) plus its transcripts.jsonl.

A run COUNTS toward the evidence only if all of these hold:
  * the seller SHA-256 recorded in the run equals the SHA-256 of the current my_seller.py;
  * zero buyer turns fell back to the scripted buyer;
  * QuidCraft and the baseline played the same scenarios (same ids, same buyer model, same seed);
  * the run is real (not a mock-transport rehearsal).
The evidence is "conclusive" only if, among counted runs: at least 200 negotiations per seller for every buyer model, at least
two independent model families, and zero policy or truthfulness violations. Anything less is reported as a pilot, with the
reason. For each counted buyer model: deal rate, margin kept, score, violations, deadlocks, and the paired score difference with
a 95% bootstrap confidence interval (resampling negotiations, paired by scenario)."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("research", "research/v523", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import hashlib, json, random, statistics, sys
from pathlib import Path

try:
    from model_arena import family
except Exception:
    def family(model):
        return str(model)

MIN_PER_MODEL, MIN_FAMILIES = 200, 2
SELLER_SHA = hashlib.sha256((_ROOT / "my_seller.py").read_bytes()).hexdigest()


def boot_ci(diffs, reps=10000, seed=1):
    r = random.Random(seed)
    n = len(diffs)
    means = sorted(statistics.mean(r.choices(diffs, k=n)) for _ in range(reps))
    return means[int(0.025 * reps)], means[int(0.975 * reps)]


def load_run(folder):
    res_f, tr_f = folder / "results.json", folder / "transcripts.jsonl"
    if not (res_f.exists() and tr_f.exists()):
        return None
    meta = json.loads(res_f.read_text(encoding="utf-8"))
    rows = [json.loads(l) for l in tr_f.read_text(encoding="utf-8").splitlines() if l.strip()]
    ours = {r["result"]["id"]: r["result"] for r in rows if not r["seller"].startswith("baseline")}
    base = {r["result"]["id"]: r["result"] for r in rows if r["seller"].startswith("baseline")}
    b = meta.get("buyer_llm") or {}
    return {"folder": f"reports/{folder.name}", "meta": meta, "ours": ours, "base": base,
            "model": f"{b.get('provider', '?')} / {b.get('model', '?')}", "model_id": str(b.get("model", "?"))}


def judge(run):
    m, why = run["meta"], []
    if m.get("seller_sha256") != SELLER_SHA:
        why.append("seller hash differs from the current my_seller.py" if m.get("seller_sha256") else "no seller hash recorded")
    if m.get("buyer_fallback_turns", 1) != 0:
        why.append(f"{m.get('buyer_fallback_turns', '?')} buyer turns fell back to the scripted buyer")
    if m.get("transport") != "https":
        why.append("not a real network run (mock transport)")
    if set(run["ours"]) != set(run["base"]) or not run["ours"]:
        why.append("the two sellers did not play the same scenarios")
    return why


def stats(rows):
    res = list(rows.values())
    deals = [x for x in res if x["deal"]]
    return {"n": len(res), "deal_rate": len(deals) / len(res), "margin": statistics.mean(x["margin_kept"] for x in deals) if deals else 0.0,
            "score": 100 * statistics.mean(x["score"] for x in res),
            "violations": sum(x["policy_violations"] + x["truth_violations"] for x in res),
            "deadlocks": sum(bool(x["deadlock"]) for x in res)}


def main():
    runs = [r for r in (load_run(f) for f in sorted((_ROOT / "reports").glob("live*")) if f.is_dir()) if r]
    counted, listed = [], []
    for r in runs:
        why = judge(r)
        listed.append((r, why))
        if not why:
            counted.append(r)
    by_model = {}
    for r in counted:
        g = by_model.setdefault(r["model_id"], {"model": r["model"], "ours": {}, "base": {}, "runs": []})
        g["ours"].update({f"{r['folder']}:{k}": v for k, v in r["ours"].items()})
        g["base"].update({f"{r['folder']}:{k}": v for k, v in r["base"].items()})
        g["runs"].append(r["folder"])
    table = []
    for mid, g in by_model.items():
        d = [100 * (g["ours"][k]["score"] - g["base"][k]["score"]) for k in g["ours"]]
        lo, hi = boot_ci(d)
        table.append({"model_id": mid, "model": g["model"], "family": family(mid), "runs": g["runs"], "ours": stats(g["ours"]),
                      "baseline": stats(g["base"]), "paired_diff": statistics.mean(d), "ci95": [lo, hi]})
    gates = [
        ("at least %d negotiations per seller for every counted buyer model" % MIN_PER_MODEL,
         bool(table) and all(t["ours"]["n"] >= MIN_PER_MODEL for t in table)),
        ("at least %d independent model families" % MIN_FAMILIES, len({t["family"] for t in table}) >= MIN_FAMILIES),
        ("zero fallback buyer turns in every counted run", bool(counted) and all(r["meta"].get("buyer_fallback_turns") == 0 for r in counted)),
        ("identical scenarios for QuidCraft and the baseline", bool(counted)),
        ("seller code hash recorded and equal to the current file in every counted run", bool(counted)),
        ("zero policy and truthfulness violations", bool(table) and all(t["ours"]["violations"] == 0 for t in table)),
    ]
    conclusive = all(ok for _, ok in gates)
    L = ["# Live LLM-buyer evidence", "", f"Seller under test: `my_seller.py`, SHA-256 `{SELLER_SHA}`.", "",
         f"**Status: {'CONCLUSIVE' if conclusive else 'PILOT, not conclusive'}.** A run counts only if its recorded seller hash equals the hash above, "
         "no buyer turn fell back to the scripted buyer, both sellers played the same scenarios and the transport was a real network.", "",
         "## Gates", "", "| gate | met |", "|---|---|"] + [f"| {t} | {'yes' if ok else 'NO'} |" for t, ok in gates]
    L += ["", "## Counted runs by buyer model", ""]
    if table:
        L += ["| buyer model | family | negotiations per seller | QuidCraft score | baseline score | paired difference (95% CI) | deal rate Q / base | margin Q / base | violations | deadlocks Q / base |",
              "|---|---|---:|---:|---:|---|---|---|---:|---|"]
        for t in table:
            o, b = t["ours"], t["baseline"]
            L.append(f"| `{t['model']}` | {t['family']} | {o['n']} | {o['score']:.1f} | {b['score']:.1f} | {t['paired_diff']:+.1f} ({t['ci95'][0]:+.1f} to {t['ci95'][1]:+.1f}) | "
                     f"{o['deal_rate']:.0%} / {b['deal_rate']:.0%} | {o['margin']:.0%} / {b['margin']:.0%} | {o['violations']} | {o['deadlocks']} / {b['deadlocks']} |")
    else:
        L.append("No run qualifies yet. Run `llm\\run_live_evidence.bat` (or `sh llm/run_live_evidence.sh`) with your own keys, then this script again.")
    L += ["", "## Runs found and why each does or does not count", "", "| folder | buyer model | negotiations per seller | counts | reason |", "|---|---|---:|---|---|"]
    for r, why in listed:
        L.append(f"| `{r['folder']}` | `{r['model']}` | {len(r['ours'])} | {'yes' if not why else 'no'} | {'; '.join(why) or '-'} |")
    L += ["", "Older runs recorded before the harness stored a seller hash have no `results.json` and are not listed; they are not evidence about this file."]
    (_ROOT / "reports" / "live_evidence.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (_ROOT / "reports" / "live_evidence.json").write_text(json.dumps({"seller_sha256": SELLER_SHA, "conclusive": conclusive, "gates": gates, "models": table}, indent=1, default=str), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
