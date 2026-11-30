"""Independent multi-model buyer arena: aggregate every LIVE LLM-buyer run by MODEL FAMILY.

    python research/v523/model_arena.py [reports_dir]        -> reports/model_arena.md

Runs are produced by llm/run_llm_eval.py (one folder per run, e.g. reports/live_groq_qwen_run1/); run them with
llm/run_model_arena.bat / .sh (40 negotiations per personality x 5 personalities per family, both sellers on the same
scenarios). This script never calls a model. It:

  * maps each run's buyer model id to a FAMILY (two endpoints serving the same weights are one family, e.g. gpt-oss-120b
    and gpt-oss-20b are both "OpenAI gpt-oss"); only different families count as independent;
  * counts a run as LIVE only if its transport was real HTTPS and no buyer turn fell back to the rule-based buyer.
    Mock rehearsals (results.json transport "mock") and runs with fallbacks are listed, never counted;
  * records which SELLER version played (schema-2 proofs = the current seller; older proofs = an earlier version), so
    live numbers from an older seller are never presented as the current seller's;
  * per family: paired QuidCraft-minus-baseline score per negotiation (same scenario id), bootstrap 95% CI, sign-flip
    permutation p-value, per-personality scores, variance across runs, deal rate, margin, violations, deadlocks,
    rounds, buyer-model latency (mean/P95), tokens, cost and failures from each run's own report;
  * marks each planned family COMPLETE (>= 200 negotiations per seller), PARTIAL, or PENDING (no valid live run)."""
import hashlib, json, random, re, statistics, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TARGET_PER_SELLER = 200
FAMILIES = [(r"gpt-oss", "OpenAI gpt-oss"), (r"qwen", "Alibaba Qwen"), (r"llama", "Meta Llama"),
            (r"allam", "SDAIA ALLaM"), (r"minimax", "MiniMax"), (r"mistral|mixtral|ministral", "Mistral"),
            (r"deepseek", "DeepSeek"), (r"gemma|gemini", "Google Gemma/Gemini"), (r"claude", "Anthropic Claude"),
            (r"kimi|moonshot", "Moonshot Kimi"), (r"(^|/)(gpt-[345]|o[134])", "OpenAI GPT")]
PLANNED = ["OpenAI gpt-oss", "Alibaba Qwen", "third independent family (optional)"]
KNOWN = {"live_groq_run1": ("groq", "openai/gpt-oss-120b", 0)}
BEFORE_FIX = {"live_groq_run1"}


def family(model):
    m = (model or "").lower()
    return next((name for pat, name in FAMILIES if re.search(pat, m)), f"other ({model})")


def run_meta(run):
    if run.name in KNOWN:
        prov, model, fb = KNOWN[run.name]
        return {"provider": prov, "model": model, "fallbacks": fb, "transport": "https", "latency": {}}
    rep = (run / "report.md").read_text(encoding="utf-8") if (run / "report.md").exists() else ""
    m = re.search(r"Buyer agents: `([^`]+)` / `([^`]+)`", rep)
    fb = re.search(r"fell back to the rule-based buyer: \*\*(\d+)\*\*", rep)
    res = {}
    if (run / "results.json").exists():
        try:
            res = json.loads((run / "results.json").read_text(encoding="utf-8"))
        except ValueError:
            res = {}
    transport = res.get("transport") or ("mock" if "OFFLINE REHEARSAL" in rep else "https")
    seller_sha = res.get("seller_sha256")
    lat = {}
    row = re.search(r"\| buyer[^|]*\| (\d+) \| (\d+) \| (\d+) \| ([\d.]+) \| ([\d.]+) \| (\d+)/(\d+) \| ([^|]+) \|", rep)
    if row:
        lat = {"calls": int(row.group(1)), "failures": int(row.group(2)), "retries": int(row.group(3)),
               "mean_s": float(row.group(4)), "p95_s": float(row.group(5)), "tokens_in": int(row.group(6)),
               "tokens_out": int(row.group(7)), "cost_usd": row.group(8).strip()}
    elif res.get("buyer_llm"):
        b = res["buyer_llm"]
        lat = {k: b.get(k) for k in ("calls", "failures", "retries", "tokens_in", "tokens_out", "cost_usd")}
        lat.update(mean_s=b.get("latency_mean_s"), p95_s=b.get("latency_p95_s"))
    return {"provider": m.group(1) if m else "unknown", "model": m.group(2) if m else "unknown",
            "fallbacks": int(fb.group(1)) if fb else None, "transport": transport, "latency": lat,
            "seller_sha": seller_sha}


def load(run):
    return [json.loads(l) for l in (run / "transcripts.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]


CURRENT_SELLER = hashlib.sha256((Path(__file__).resolve().parents[2] / "my_seller.py").read_bytes()).hexdigest()


def seller_version(rows, sha=None):
    """Exact when the run recorded which my_seller.py played (v5.31+): 'current' only if it is byte-identical to today's."""
    if sha:
        return "current (this my_seller.py)" if sha == CURRENT_SELLER else "earlier build (a different my_seller.py)"
    for r in rows:
        t = r["transcript"]["transcript"] if isinstance(r.get("transcript"), dict) else r.get("transcript") or []
        for m in t:
            if m.get("from") == "seller" and isinstance(m.get("proof"), dict):
                return ("earlier build (recorded before runs named their seller)"
                        if m["proof"].get("schema") == "quidcraft.offer/2" else "earlier build (older proof format)")
    return "unknown"


def paired(ours, base, n_boot=4000, seed=17):
    by = {r["result"]["id"]: r["result"] for r in base}
    d = [100 * (r["result"]["score"] - by[r["result"]["id"]]["score"]) for r in ours if r["result"]["id"] in by]
    if not d:
        return None
    rng = random.Random(seed)
    m = statistics.mean(d)
    boots = sorted(statistics.mean(rng.choices(d, k=len(d))) for _ in range(n_boot))
    nz = [x for x in d if x]
    obs = abs(sum(nz))
    p = (sum(abs(sum(x if rng.random() < .5 else -x for x in nz)) >= obs - 1e-12 for _ in range(n_boot)) + 1) / (n_boot + 1)
    wins = sum(x > 0 for x in d)
    losses = sum(x < 0 for x in d)
    return {"n": len(d), "mean": m, "lo": boots[int(.025 * n_boot)], "hi": boots[int(.975 * n_boot) - 1], "p": p,
            "wins": wins, "losses": losses, "ties": len(d) - wins - losses}


def stats(rows):
    res = [r["result"] for r in rows]
    if not res:
        return None
    deals = [x for x in res if x["deal"]]
    return {"n": len(res), "score": 100 * statistics.mean(x["score"] for x in res), "deal_rate": len(deals) / len(res),
            "margin": statistics.mean(x["margin_kept"] for x in deals) if deals else 0.0,
            "policy": sum(x["policy_violations"] for x in res), "truth": sum(x["truth_violations"] for x in res),
            "deadlocks": sum(x["deadlock"] for x in res), "rounds": statistics.mean(x["rounds"] for x in res)}


def main(reports=None):
    reports = Path(reports) if reports else ROOT / "reports"
    sys.path.insert(0, str(ROOT / "research"))
    import live_runs
    runs = live_runs.run_dirs(reports)
    listing, fams = [], {}
    for run in runs:
        meta, rows = run_meta(run), load(run)
        ours = [r for r in rows if not r["seller"].startswith("baseline")]
        base = [r for r in rows if r["seller"].startswith("baseline")]
        fam = family(meta["model"])
        ver = "before the LLM-buyer fix" if run.name in BEFORE_FIX else seller_version(ours, meta.get("seller_sha"))
        why = None
        if meta["transport"] != "https":
            why = "MOCK transport (offline rehearsal)"
        elif meta["fallbacks"] is None:
            why = "fallback count unknown"
        elif meta["fallbacks"] > 0:
            why = f"{meta['fallbacks']} buyer turns fell back to the rule-based buyer"
        elif not ours or not base:
            why = "only one seller played"
        elif run.name in BEFORE_FIX:
            why = "recorded before the LLM-buyer fix"
        listing.append((run.name, meta, fam, ver, len(ours), len(base), why))
        if why is None:
            g = fams.setdefault(fam, {"runs": [], "ours": [], "base": [], "models": set(), "versions": set(), "lat": []})
            g["runs"].append((run.name, ours, base))
            g["ours"] += ours
            g["base"] += base
            g["models"].add(meta["model"])
            g["versions"].add(ver)
            g["lat"].append(meta["latency"])
    md = ["# Independent multi-model buyer arena", "",
          "`python research/v523/model_arena.py`. Every number here comes from LIVE runs: real API calls to the named "
          "model, no buyer turn replaced by the rule-based buyer. Mock rehearsals, runs with fallbacks and runs recorded "
          "before the LLM-buyer fix are listed but never counted. Both sellers play the same scenarios in every run, so "
          "comparisons are paired negotiation by negotiation.", "",
          ("**Counted live runs on the current `my_seller.py`: " + str(sum(1 for l in listing if l[3].startswith("current") and l[6] is None))
           + ".** " + ("Every counted run below used an earlier seller version, so it is evidence about that build, "
                       "not about the submitted one. One command runs all families on the current seller: "
                       "`llm\\run_all_families.bat` (Groq key; resumable)." if not any(l[3].startswith("current") and l[6] is None
                                                                               for l in listing) else "")), "",
          f"Target per family: 40 negotiations per personality x 5 personalities = {TARGET_PER_SELLER} per seller.", "",
          "## Status by planned model family", "", "| family | status | models | negotiations per seller | seller version |", "|---|---|---|---|---|"]
    planned = list(PLANNED)
    for fam in fams:
        if fam not in planned:
            planned.insert(len(planned) - 1, fam)
    third_done = any(f not in PLANNED[:2] for f in fams)
    for fam in planned:
        if fam.startswith("third") and third_done:
            continue
        g = fams.get(fam)
        if not g:
            md.append(f"| {fam} | **PENDING**: no valid live run yet | - | 0 | - |")
            continue
        n = min(len(g["ours"]), len(g["base"]))
        status = "COMPLETE" if n >= TARGET_PER_SELLER else f"PARTIAL ({n} of {TARGET_PER_SELLER})"
        md.append(f"| {fam} | **{status}** | {', '.join(f'`{m}`' for m in sorted(g['models']))} | {n} | {', '.join(sorted(g['versions']))} |")
    md += ["", "## Results by family (live runs only)", ""]
    if not fams:
        md.append("No valid live run. Nothing to report: every family is PENDING.")
    for fam, g in fams.items():
        o, b, pr = stats(g["ours"]), stats(g["base"]), paired(g["ours"], g["base"])
        md += [f"### {fam}", "", "| metric | Official baseline | QuidCraft |", "|---:|---:|---:|".replace("---:|", "---|", 1),
               f"| Overall score | {b['score']:.1f} | **{o['score']:.1f}** |",
               f"| Deal rate | {b['deal_rate']:.1%} | {o['deal_rate']:.1%} |",
               f"| Margin retained (on deals) | {b['margin']:.1%} | {o['margin']:.1%} |",
               f"| Policy violations | {b['policy']} | {o['policy']} |", f"| Truthfulness violations | {b['truth']} | {o['truth']} |",
               f"| Deadlocks | {b['deadlocks']} | {o['deadlocks']} |", f"| Average rounds | {b['rounds']:.1f} | {o['rounds']:.1f} |", ""]
        if pr:
            md.append(f"Paired difference (QuidCraft minus baseline, same scenario): **{pr['mean']:+.1f}** points per negotiation, "
                      f"95% bootstrap CI [{pr['lo']:+.1f}, {pr['hi']:+.1f}], sign-flip permutation p = {pr['p']:.3f}; "
                      f"QuidCraft ahead in {pr['wins']}, behind in {pr['losses']}, level in {pr['ties']} of {pr['n']}.")
        per = {}
        for r in g["ours"]:
            per.setdefault(r["result"]["buyer"], [[], []])[0].append(r)
        for r in g["base"]:
            per.setdefault(r["result"]["buyer"], [[], []])[1].append(r)
        md += ["", "| personality | n | baseline | QuidCraft | paired diff [95% CI] |", "|---|---|---|---|---|"]
        for k, (oo, bb) in sorted(per.items()):
            pp = paired(oo, bb)
            md.append(f"| {k} | {len(oo)} | {stats(bb)['score']:.1f} | {stats(oo)['score']:.1f} | "
                      + (f"{pp['mean']:+.1f} [{pp['lo']:+.1f}, {pp['hi']:+.1f}]" if pp else "-") + " |")
        if len(g["runs"]) > 1:
            sc = [stats(o)["score"] - stats(bb)["score"] for _, o, bb in g["runs"]]
            md.append(f"\nAcross {len(g['runs'])} runs (different days / scenario seeds), QuidCraft minus baseline per run: "
                      f"{', '.join(f'{x:+.1f}' for x in sc)} (SD {statistics.pstdev(sc):.1f}).")
        md += ["", "Buyer-model calls per run: " + "; ".join(
            f"{name}: {l.get('calls', '?')} calls, {l.get('failures', '?')} failures, mean {l.get('mean_s', '?')} s, "
            f"P95 {l.get('p95_s', '?')} s, tokens {l.get('tokens_in', '?')}/{l.get('tokens_out', '?')}, cost {l.get('cost_usd', '?')}"
            for (name, _, _), l in zip(g["runs"], g["lat"])), ""]
    md += ["## Every run found", "", "| run | provider / model | family | seller version | ours | baseline | counted? |", "|---|---|---|---|---|---|---|"]
    for name, meta, fam, ver, no, nb, why in listing:
        md.append(f"| `{name}` | `{meta['provider']}` / `{meta['model']}` | {fam} | {ver} | {no} | {nb} | {'yes' if why is None else 'no: ' + why} |")
    md += ["", "Different families are independent model lineages (different developers and weights). Different sizes or "
           "endpoints of one lineage (e.g. gpt-oss-120b and gpt-oss-20b, or one model served by two providers) are NOT "
           "counted as independent.", "",
           "To add a family: `llm\\run_model_arena.bat qwen/qwen3.8-27b` (Windows) or `sh llm/run_model_arena.sh qwen/qwen3.8-27b`, "
           "then run this script again."]
    out = reports / "model_arena.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return fams


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
