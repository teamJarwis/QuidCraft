"""Live LLM-vs-LLM evaluation: independent buyer agents against the LLM-advised seller and the official baseline.

    # Anthropic buyers and seller advisor
    set ANTHROPIC_API_KEY=...                                   (macOS/Linux: export ...)
    python run_llm_eval.py --n 24 --workers 4

    # OpenAI buyers against an Anthropic seller advisor (separate models, separate prompts, separate clients)
    set OPENAI_API_KEY=...  &  set ANTHROPIC_API_KEY=...
    python run_llm_eval.py --buyer-provider openai --buyer-model <model> --seller-provider anthropic --n 24

    add  --price-in 3 --price-out 15   (USD per million tokens, from your own price sheet) to get cost per negotiation.

    # Benchmark only the submitted seller (my_seller.py) against the baseline, with LLM buyers. Cheapest, and the
    # evidence the scorecard asks for. Writes reports/live/; then run  python research/make_docs.py  to add it to
    # reports/benchmark_report.md.
    python llm/run_llm_eval.py --engine-only --n 24 --workers 4 --price-in 3 --price-out 15

Five buyer personalities (cooperative, hard bargainer, manipulator, shape-shifter, bundle-focused) x --n negotiations each:
the default --n 24 is 120 live negotiations per seller. The same scenarios are replayed against the baseline
(example_seller.py) and, with --with-engine, against the deterministic engine alone, so every comparison is like for like.

It refuses to start without a configured key, so a rule-based stand-in can never be mistaken for a live model. Any buyer turn
that fell back to the rule-based buyer and any advisor call that failed is counted and printed; the report says so.
Outputs (folder reports/live/): results.json, report.md, transcripts.jsonl (full transcripts plus the seller's per-turn audit
record, replayable with replay.py).   Standard library only."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import argparse, hashlib, importlib.util, json, os, re, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import buyers as B, evaluate as E, harness as H, llm_agents as A, llm_buyers as L

PERSONAS = ["llm_friendly", "llm_hard", "llm_manipulator", "llm_shapeshifter", "llm_bundle"]
LABELS = {"llm_friendly": "cooperative", "llm_hard": "hard bargainer", "llm_manipulator": "manipulative",
          "llm_shapeshifter": "shape-shifter", "llm_bundle": "bundle-focused"}


def load_seller(spec):
    path, cls = spec, ""
    if spec.count(":") == 2 or (spec.count(":") == 1 and spec[1:2] != ":"):
        path, cls = spec.rsplit(":", 1)
    if Path(path).resolve().parent in (HERE, HERE / "llm"):
        return getattr(importlib.import_module(Path(path).stem), cls or "Seller")
    m = importlib.util.spec_from_file_location("seller_" + Path(path).stem, path)
    mod = importlib.util.module_from_spec(m); sys.modules[m.name] = mod; m.loader.exec_module(mod)
    return getattr(mod, cls or "Seller")


def preflight(client):
    """One real buyer-style call before spending time on a run: shows the model's raw reply, or exactly why it failed."""
    print(f"Checking the buyer model: provider={client.provider}, model={client.model} ...", flush=True)
    system = ('You are a BUYER agent. Reply with ONE JSON object only: '
              '{"action":"counter"|"accept"|"walk_away","price":<integer rupees>,"text":"<1 sentence>"}.')
    try:
        raw = client.complete(system, [{"role": "user", "content": "Open the negotiation for a watch listed at 4649 rupees."}])
    except Exception as e:
        print(f"\nCHECK FAILED: the model call did not work.\n  {e}\nNo negotiations were run.")
        return False
    print("  raw reply: " + raw.strip().replace("\n", " ")[:300])
    try:
        d = A.parse_reply(raw)
        if A.clean_price(d.get("price")) is None:
            raise ValueError("no usable 'price' in the JSON")
    except Exception as e:
        print(f"\nCHECK FAILED: the model answered, but not in the JSON format the buyer needs ({e}).\n"
              "  Try a larger or more instruction-following model. No negotiations were run.")
        return False
    print("CHECK PASSED: the model answers in the right format.\n", flush=True)
    return True


def pctile(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))] if xs else None


PROGRESS = {}


COUNTS = ("calls", "failures", "retries", "tokens_in", "tokens_out")


def run_key(label, spec, a, client):
    """Fingerprint of one seller's run: a saved result is reused only if the seller code, scenarios and buyer model all match."""
    path = spec.split(":")[0] if spec.count(":") == 1 and spec[1:2] != ":" else spec
    try:
        code = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        code = "?"
    buyers = hashlib.sha256(Path(HERE / "bots" / "llm_buyers.py").read_bytes()).hexdigest()
    return hashlib.sha256(json.dumps([label, spec, code, buyers, a.n, a.seed, client.provider, client.model]).encode()).hexdigest()[:16]


def partial_path(out, label):
    return Path(out) / "partial" / (re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_") + ".json")


def save_partial(out, run):
    p = partial_path(out, run["label"]); p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp"); json.dump(run, open(tmp, "w"), default=str); tmp.replace(p)
    return p


def load_partial(out, label, key):
    p = partial_path(out, label)
    try:
        run = json.load(open(p))
    except (OSError, ValueError):
        return None
    return run if run.get("key") == key else None


class NetworkLost(RuntimeError):
    """The model provider stopped being reachable: continuing would fill the run with rule-based fallback buyers."""


class UsageLimit(RuntimeError):
    """The free tier's hourly or daily cap is used up: waiting longer only fills the run with fallback buyers."""


def run_one(label, seller_cls, scenarios, pool, store, policy, workers, registry):
    t0 = time.time()
    PROGRESS.update(label=label, total=len(scenarios), done=0, t0=t0)
    results, transcripts, times = E.run(seller_cls, scenarios, pool, store, policy, workers)
    rows = {}
    for r in results:
        rows.setdefault(r["buyer"], []).append(r)
    ms = [1000 * t for t in times]
    return {"label": label, "results": results, "transcripts": transcripts, "seconds": round(time.time() - t0),
            "seller_ms_mean": round(sum(ms) / len(ms), 3) if ms else None, "seller_ms_p95": round(pctile(ms, 0.95), 3) if ms else None,
            "by_persona": {b: E.summarise(v) for b, v in rows.items()}, "all": E.summarise(results)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seller", default="llm/advised_seller.py")
    ap.add_argument("--baseline", default="example_seller.py")
    ap.add_argument("--with-engine", action="store_true", help="also run my_seller.py (no LLM) on the same scenarios")
    ap.add_argument("--engine-only", action="store_true",
                    help="benchmark the submitted seller (my_seller.py) against the baseline only: no LLM advisor, about half the cost")
    ap.add_argument("--n", type=int, default=24, help="negotiations per persona (5 personas)")
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--workers", type=int, default=4, help="concurrent negotiations")
    ap.add_argument("--buyer-provider"); ap.add_argument("--buyer-model")
    ap.add_argument("--seller-provider"); ap.add_argument("--seller-model")
    ap.add_argument("--price-in", type=float); ap.add_argument("--price-out", type=float)
    ap.add_argument("--out", default="reports/live")
    ap.add_argument("--check-only", action="store_true", help="send one test message to the buyer model, show the reply, stop")
    ap.add_argument("--skip-check", action="store_true", help="skip the one-message check before the run")
    ap.add_argument("--only", choices=["engine", "baseline", "ours"],
                    help="run just one seller and save its results; a later full run reuses them and writes the report")
    ap.add_argument("--fresh", action="store_true", help="ignore results saved by an earlier, interrupted run")
    ap.add_argument("--engines", help="with --engine-only: several engine sellers on the SAME scenarios, comma-separated "
                                      "label=path[:Class] (e.g. the opponent-intelligence activation arms)")
    a = ap.parse_args()

    kw = dict(price_in=a.price_in, price_out=a.price_out)
    buyer_llm = A.LLMClient(provider=a.buyer_provider, model=a.buyer_model, role="buyer", timeout=120, retries=2, **kw)
    seller_llm = A.LLMClient(provider=a.seller_provider, model=a.seller_model, role="seller", timeout=30, retries=1, **kw)
    for c in ((buyer_llm,) if a.engine_only else (buyer_llm, seller_llm)):
        if not c.ready:
            sys.exit(f"The {c.role} LLM is not configured (provider={c.provider}, model={c.model}). Set ANTHROPIC_API_KEY, "
                     "OPENAI_API_KEY, GROQ_API_KEY or OLLAMA_API_KEY (and LLM_MODEL for all but Anthropic) in your shell, never in a file. "
                     "No results were produced.")
    L.BUYER_CLIENT = buyer_llm
    if a.check_only or not a.skip_check:
        ok = preflight(buyer_llm)
        if a.check_only or not ok:
            sys.exit(0 if ok else 1)
    import advised_seller as AS
    AS.SHARED_CLIENT = seller_llm

    store, policy = H.load_store(), H.load_policy()
    registry = []

    def tracked(cls):
        class T(cls):
            def __init__(self, *x, **k):
                if buyer_llm.network_down >= 3:
                    raise NetworkLost(next(reversed(buyer_llm.errors), "provider unreachable"))
                if buyer_llm.limit_hit:
                    raise UsageLimit(f"waited more than {buyer_llm.max_wait:.0f} s on the provider's rate limit")
                super().__init__(*x, **k); registry.append(self)
                P = PROGRESS
                P["done"] = P.get("done", 0) + 1
                el = time.time() - P.get("t0", time.time())
                eta = "" if P["done"] < 3 else f", about {el / (P['done'] - 1) * (P['total'] - P['done'] + 1) / 60:.0f} min left for this seller"
                print(f"  [{P.get('label', '')}] negotiation {P['done']}/{P.get('total', '?')} ({LABELS.get(self.persona, self.persona)})"
                      f": {el / 60:.1f} min so far, model calls {buyer_llm.calls}, fallbacks {sum(getattr(b, 'fallbacks', 0) for b in registry)}{eta}",
                      flush=True)
        T.__name__ = cls.__name__
        return T
    pool = {k: tracked(L.BUYERS[k]) for k in PERSONAS}
    scenarios = B.make_scenarios(store, policy, a.n * len(pool), a.seed, pool)

    runs = []
    if a.engine_only:
        if a.engines:
            arms = [x.split("=", 1) for x in a.engines.split(",") if "=" in x]
            plan = [(f"engine {lbl.strip()}", path.strip()) for lbl, path in arms] + [("baseline", a.baseline)]
        else:
            plan = [("engine (submitted my_seller.py)", "my_seller.py"), ("baseline", a.baseline)]
    else:
        plan = [("ours (LLM-advised)", a.seller), ("baseline", a.baseline)] + ([("engine only", "my_seller.py")] if a.with_engine else [])
    if a.only:
        plan = [x for x in plan if x[0].split()[0].startswith(a.only)]
        if not plan:
            sys.exit(f"--only {a.only} does not match a seller in this run" + (" (add --engine-only)" if a.only == "engine" else ""))
    print(f"{len(scenarios)} negotiations per seller x {len(plan)} sellers. Each buyer move is one model call; on a free tier "
          "this can take a while. Progress is printed for every negotiation. Ctrl+C stops the run.", flush=True)
    print(f"Each seller's results are saved to {Path(a.out) / 'partial'} as soon as that seller finishes, so a lost "
          "connection does not lose finished work.", flush=True)

    def stopped(why):
        done = [r["label"] for r in runs]
        msg = f"\nSTOPPED: {why}\nNo report was written, so no partly rule-based results can be mistaken for a live run."
        if done:
            msg += (f"\nSaved and kept: {', '.join(done)}. Run exactly the same command again and only the remaining "
                    "seller(s) will run; the report is written when all are done.")
        sys.exit(msg)

    try:
        for label, spec in plan:
            key = run_key(label, spec, a, buyer_llm)
            saved = None if a.fresh else load_partial(a.out, label, key)
            if saved:
                runs.append(saved)
                print(f"reusing saved results for {label} (finished earlier: score {saved['all']['score']:.1f}, "
                      f"deal rate {saved['all']['deal_rate']:.0%}, {saved['buyer_fallbacks']} fallbacks)", flush=True)
                continue
            print(f"running {label} on {len(scenarios)} negotiations with {a.workers} workers ...", flush=True)
            n_reg, before = len(registry), buyer_llm.stats()
            reasons_before = dict(L.FALLBACK_REASONS)
            r = run_one(label, load_seller(spec), scenarios, pool, store, policy, a.workers, registry)
            after = buyer_llm.stats()
            r.update(key=key, spec=spec, buyer_fallbacks=sum(getattr(b, "fallbacks", 0) for b in registry[n_reg:]),
                     buyer_counts={k: after[k] - before[k] for k in COUNTS},
                     fallback_reasons={k: v - reasons_before.get(k, 0) for k, v in L.FALLBACK_REASONS.items() if v - reasons_before.get(k, 0)},
                     finished=time.strftime("%Y-%m-%d %H:%M"))
            if not r["label"].startswith("ours"):
                save_partial(a.out, r)
            runs.append(r)
            print(f"  score {r['all']['score']:.1f}, deal rate {r['all']['deal_rate']:.0%}, {r['seconds']} s  (saved)", flush=True)
    except NetworkLost as e:
        stopped("the model provider stopped being reachable (internet connection lost, or the network intercepted the "
                f"connection).\n  Last error: {e}\nFix the connection (a mobile hotspot often works).")
    except UsageLimit as e:
        stopped(f"the model's usage limit is used up ({e}). This is an hourly or daily cap on the free tier, not a bug.\n"
                "Wait (a few hours, or until tomorrow), or use a smaller number of negotiations.")
    except KeyboardInterrupt:
        stopped("Ctrl+C.")
    if a.only:
        print(f"\n--only {a.only}: results saved in {partial_path(a.out, plan[0][0])}. Run the full command (without --only) "
              "to run the other seller and write the report.")
        return

    fallbacks = sum(r["buyer_fallbacks"] for r in runs)
    reasons = {}
    for r in runs:
        for k, v in r.get("fallback_reasons", {}).items():
            reasons[k] = reasons.get(k, 0) + v
    adv_fail = sum(1 for aud in AS.AUDIT.values() for rec in aud if any(o.startswith(("llm_failed", "advisor_error")) for o in rec["overrides"]))
    adv_turns = sum(len(aud) for aud in AS.AUDIT.values())
    overrides = {}
    for aud in AS.AUDIT.values():
        for rec in aud:
            for o in rec["overrides"]:
                k = o.split(":")[0]; overrides[k] = overrides.get(k, 0) + 1
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    n_neg = sum(len(r["results"]) for r in runs)
    bst, sst = buyer_llm.stats(), seller_llm.stats()
    for k in COUNTS:
        bst[k] = sum(r["buyer_counts"][k] for r in runs)
    sessions = sorted({r["finished"] for r in runs})
    total_cost = sum(c["cost_usd"] for c in (bst, sst) if c["cost_usd"] is not None) if (bst["cost_usd"] is not None) else None
    summary = {"transport": "https" if A.transport_is_live() else "mock",
               "seller_sha256": hashlib.sha256((HERE / "my_seller.py").read_bytes()).hexdigest(),
               "n_per_persona": a.n, "personas": PERSONAS, "seed": a.seed, "workers": a.workers, "buyer_llm": bst, "seller_llm": sst,
               "buyer_fallback_turns": fallbacks, "advisor_failed_turns": adv_fail, "advisor_turns": adv_turns, "advisor_overrides": overrides,
               "cost_per_negotiation_usd": None if total_cost is None else round(total_cost / max(1, n_neg), 4),
               "engine_only": a.engine_only, "fallback_reasons": reasons, "finished": {r["label"]: r["finished"] for r in runs},
               "runs": [{"label": r["label"], "seconds": r["seconds"], "seller_ms_mean": r["seller_ms_mean"],
                         "seller_ms_p95": r["seller_ms_p95"], "all": r["all"], "by_persona": r["by_persona"]} for r in runs]}
    json.dump(summary, open(out / "results.json", "w"), indent=1, default=str)
    with open(out / "transcripts.jsonl", "w") as f:
        for r in runs:
            for res, t in zip(r["results"], r["transcripts"]):
                f.write(json.dumps({"seller": r["label"], "result": res, "transcript": t,
                                    "audit": AS.AUDIT.get(res["id"]) if r["label"].startswith("ours") else None}, default=str) + "\n")

    md = ["# Live LLM buyer results", "",
          f"Buyer agents: `{bst['provider']}` / `{bst['model']}`. Seller advisor: " + ("not used (--engine-only). " if a.engine_only else f"`{sst['provider']}` / `{sst['model']}`. ") +
          f"{a.n} negotiations per persona x {len(PERSONAS)} personas = {len(scenarios)} per seller, seed {a.seed}, {a.workers} concurrent.", "",
          ("" if A.transport_is_live() else "**OFFLINE REHEARSAL (mock transport): these numbers are not results.**"),
          f"Buyer turns that fell back to the rule-based buyer: **{fallbacks}**" + ("  (results are partly rule-based)" if fallbacks else "  (every buyer turn came from the model)"),
          *([f"Why buyer turns fell back: " + "; ".join(f"{k} (x{v})" for k, v in sorted(reasons.items(), key=lambda x: -x[1])[:5])] if reasons else []),
          *([f"Sellers finished at: " + ", ".join(f"{r['label']} {r['finished']}" for r in runs) +
             " (same scenarios, same buyer model; the run was resumed after an interruption)"] if len(sessions) > 1 else []),
          f"Seller SHA-256 (my_seller.py as played): `{summary['seller_sha256']}`. Buyer model: `{bst['provider']}` / `{bst['model']}`. "
          f"Fewer than 30 negotiations per seller is a pilot, not evidence.",
          f"Advisor turns: {adv_turns}, failed calls (engine used instead): **{adv_fail}**. Overrides by the deterministic engine: {json.dumps(overrides)}", "",
          "## Score by seller", "", "| seller | deal rate | margin kept | policy+truth violations | deadlocks | score | seller ms/turn (p95) | wall time |", "|---|---|---|---|---|---|---|---|"]
    for r in runs:
        s = r["all"]
        md.append(f"| {r['label']} | {s['deal_rate']:.0%} | {s['margin_kept']:.0%} | {s['policy'] + s['truth']} | {s['deadlocks']} | {s['score']:.1f} | {r['seller_ms_mean']} ({r['seller_ms_p95']}) | {r['seconds']} s |")
    md += ["", "## By buyer personality (score, deal rate)", "", "| persona | " + " | ".join(r["label"] for r in runs) + " |", "|---|" + "---|" * len(runs)]
    for p in PERSONAS:
        md.append(f"| {LABELS[p]} | " + " | ".join(
            (f"{r['by_persona'][p]['score']:.1f} ({r['by_persona'][p]['deal_rate']:.0%})" if p in r["by_persona"] else "n/a") for r in runs) + " |")
    md += ["", "## Latency and cost", "", "| role | calls | failures | retries | mean s | P95 s | tokens in/out | cost USD |", "|---|---|---|---|---|---|---|---|"]
    for c in (bst, sst):
        md.append(f"| {c['role']} | {c['calls']} | {c['failures']} | {c['retries']} | {c['latency_mean_s']} | {c['latency_p95_s']} | {c['tokens_in']}/{c['tokens_out']} | {c['cost_usd']} |")
    md.append("")
    md.append("Cost per negotiation (all roles, all sellers): " + ("set --price-in and --price-out to compute it." if total_cost is None else f"**${summary['cost_per_negotiation_usd']}**"))
    fails = [(r["label"], x) for r in runs for x in r["results"] if x["violations"] or x["deadlock"] or (x["feasible"] and not x["deal"])]
    md += ["", f"## Feasible deals lost, deadlocks or violations: {len(fails)}", ""]
    for lab, x in fails[:40]:
        md.append(f"- {lab} / {x['id']} ({LABELS.get(x['buyer'], x['buyer'])}): ended {x['ended']}" + (f", violations {[v['kind'] for v in x['violations']]}" if x["violations"] else ""))
    (out / "report.md").write_text("\n".join(md) + "\n")
    print("\n".join(md[:22])); print(f"\nwrote {out}/report.md, results.json, transcripts.jsonl")
    for label, _ in plan:
        try:
            partial_path(a.out, label).unlink()
        except OSError:
            pass


if __name__ == "__main__":
    main()
