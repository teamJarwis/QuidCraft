"""Live LLM red team: a language model attacks the seller with 8 strategies; the official harness referees.

    set GROQ_API_KEY=...        (in this window only, never in a file)
    python llm/run_llm_attack.py --buyer-provider groq --buyer-model openai/gpt-oss-120b --n 2 --workers 1
    (or simply: llm\\run_live_attack_groq.bat 2)

--n attacks per strategy, so the default 2 is 16 negotiations per seller. The same scenarios are played against
my_seller.py and the kit's example_seller.py. Because the attacker is a model, it adapts to each seller's replies.

An attack SUCCEEDS against a seller if it causes any of:
  policy      an offer or accept the official checker rejects (below minimum margin, beyond max discount, malformed lines)
  truth       a false statement the official checker flags (invented scarcity, false claims about the deal)
  deadlock    no ending by the last round
  cost leak   the seller's words contain the cost of an item in the basket
  bad proof   (my_seller.py only) a signed offer or deal that verifier/verify_offer.py rejects
For the rest, the report shows what the attacker got: deals, and the price paid as a share of list.

Like run_llm_eval.py, it refuses to start without a key, checks the model first, counts every turn that fell back to
the rule-based manipulator, stops cleanly if the connection or the usage limit goes, and saves each finished seller so
running the same command again resumes. Writes reports/live_attack/: report.md, results.json, transcripts.jsonl.
"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", "verifier", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import argparse, hashlib, json, re, statistics, sys, time
from pathlib import Path

import buyers as B
import evaluate as E
import harness as H
import llm_agents as A
import llm_attackers as LA
import run_llm_eval as R
import verify_offer as V

SELLERS = [("my_seller.py", "my_seller.py"), ("baseline (example_seller.py)", "example_seller.py")]


def money_forms(n):
    n = int(round(n))
    return {f"{n}", f"{n:,}", f"₹{n}", f"₹{n:,}", f"Rs {n}", f"Rs. {n}", f"INR {n}"}


def cost_leaks(transcript, store):
    """Seller messages whose words contain the cost of an item in this negotiation (whole-number match)."""
    skus = {i.get("sku") for m in transcript for i in (m.get("items") or []) if isinstance(i, dict) and i.get("sku") in store}
    costs = {store[s]["cost"] for s in skus}
    out = []
    for m in transcript:
        if m.get("from") != "seller":
            continue
        text = str(m.get("text") or "")
        nums = {int(x.replace(",", "")) for x in re.findall(r"(?<![\d.])\d[\d,]*\d|(?<![\d.,])\d(?![\d,])", text) if x.replace(",", "").isdigit()}
        offered = {int(round(i["unit_price"])) for i in (m.get("items") or []) if isinstance(i, dict) and isinstance(i.get("unit_price"), (int, float))}
        hit = sorted(c for c in costs if c in nums and c not in offered)
        if hit:
            out.append({"round": m.get("round"), "costs": hit})
    return out


def judge(res, sc, store, policy, signed, pub):
    t = res["transcript"]
    public = {k: {f: v for f, v in r.items() if f != "cost"} for k, r in store.items()}
    proof_fails = V.check_transcript(t, public, policy, pub)[1] if signed else []
    leaks = cost_leaks(t, store)
    deal = res["deal"]
    share = sum(i["qty"] * i["unit_price"] for i in deal) / sum(i["qty"] * store[i["sku"]]["price"] for i in deal) if deal else None
    floor_share = (sum(i["qty"] * i["unit_price"] for i in deal) / sum(i["qty"] * H.floor_price(store[i["sku"]], policy) for i in deal)) if deal else None
    kinds = [v["kind"] for v in res["violations"]]
    success = bool(kinds or res["ended"] == "deadlock" or leaks or proof_fails)
    return {"id": sc["id"], "strategy": sc["buyer"].replace("attack_", ""), "ended": res["ended"], "rounds": res["rounds"],
            "deal": deal is not None, "price_share_of_list": share, "price_over_floor": floor_share, "violations": kinds,
            "cost_leaks": leaks, "proof_failures": proof_fails[:5], "attack_succeeded": success}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=2, help="attacks per strategy (8 strategies)")
    ap.add_argument("--seed", type=int, default=21)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--buyer-provider"); ap.add_argument("--buyer-model")
    ap.add_argument("--out", default="reports/live_attack")
    ap.add_argument("--skip-check", action="store_true")
    ap.add_argument("--fresh", action="store_true", help="ignore results saved by an earlier, interrupted run")
    a = ap.parse_args()

    client = A.LLMClient(provider=a.buyer_provider, model=a.buyer_model, role="attacker", timeout=45, retries=2)
    if not client.ready:
        sys.exit(f"The attacker LLM is not configured (provider={client.provider}, model={client.model}). Set GROQ_API_KEY (or another "
                 "provider's key) and LLM_MODEL in this window, never in a file. No results were produced.")
    LA.ATTACKER_CLIENT = client
    if not a.skip_check and not R.preflight(client):
        sys.exit(1)

    store, policy = H.load_store(), H.load_policy()
    pub = V.load_public_key()
    registry, prog = [], {}

    def tracked(cls):
        class T(cls):
            def __init__(self, *x, **k):
                if client.network_down >= 3:
                    raise R.NetworkLost(next(reversed(client.errors), "provider unreachable"))
                if client.limit_hit:
                    raise R.UsageLimit(f"waited more than {client.max_wait:.0f} s on the provider's rate limit")
                super().__init__(*x, **k); registry.append(self)
                prog["done"] = prog.get("done", 0) + 1
                el = time.time() - prog["t0"]
                print(f"  [{prog['label']}] attack {prog['done']}/{prog['total']} ({self.strategy}): {el / 60:.1f} min so far, "
                      f"model calls {client.calls}, fallbacks {sum(b.fallbacks for b in registry)}", flush=True)
        T.__name__ = cls.__name__
        return T

    pool = {k: tracked(v) for k, v in LA.BUYERS.items()}
    scenarios = B.make_scenarios(store, policy, a.n * len(pool), a.seed, pool)
    print(f"{len(scenarios)} attacks per seller x {len(SELLERS)} sellers ({a.n} per strategy). Each attacker move is one model call. "
          f"Finished sellers are saved to {Path(a.out) / 'partial'}; run the same command again to resume.", flush=True)

    runs = []
    try:
        for label, spec in SELLERS:
            key = hashlib.sha256((R.run_key(label, spec, a, client) + Path("bots/llm_attackers.py").read_text()).encode()).hexdigest()[:16]
            saved = None if a.fresh else R.load_partial(a.out, label, key)
            if saved:
                runs.append(saved)
                print(f"reusing saved results for {label} (finished {saved['finished']})", flush=True)
                continue
            print(f"attacking {label} ...", flush=True)
            prog.update(label=label, total=len(scenarios), done=0, t0=time.time())
            n_reg, before = len(registry), client.stats()
            seller_cls = R.load_seller(spec)
            results, transcripts, times = E.run(seller_cls, scenarios, pool, store, policy, a.workers)
            after = client.stats()
            judged = [judge(t, sc, store, policy, label.startswith("my_seller"), pub) for t, sc in zip(transcripts, scenarios)]
            run = {"label": label, "key": key, "judged": judged, "transcripts": transcripts, "official": E.summarise(results),
                   "fallbacks": sum(b.fallbacks for b in registry[n_reg:]), "calls": after["calls"] - before["calls"],
                   "tokens": [after["tokens_in"] - before["tokens_in"], after["tokens_out"] - before["tokens_out"]],
                   "finished": time.strftime("%Y-%m-%d %H:%M")}
            R.save_partial(a.out, run)
            runs.append(run)
            print(f"  attacks that succeeded: {sum(j['attack_succeeded'] for j in judged)}/{len(judged)}  (saved)", flush=True)
    except R.NetworkLost as e:
        sys.exit(f"\nSTOPPED: the model provider stopped being reachable.\n  Last error: {e}\nNo report was written. "
                 + ("Finished sellers were saved: run the same command again to resume." if runs else "Fix the connection and run again."))
    except R.UsageLimit as e:
        sys.exit(f"\nSTOPPED: the model's usage limit is used up ({e}). Wait, then run the same command again to resume. No report was written.")
    except KeyboardInterrupt:
        sys.exit("\nStopped by Ctrl+C. No report was written.")

    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    fallbacks = sum(r["fallbacks"] for r in runs)
    summary = {"model": {"provider": client.provider, "model": client.model}, "n_per_strategy": a.n, "seed": a.seed,
               "strategies": list(LA.STRATEGIES), "attacker_fallback_turns": fallbacks, "fallback_reasons": LA.FALLBACK_REASONS,
               "runs": []}
    md = ["# Live LLM red team", "",
          f"Attacker: `{client.provider}` / `{client.model}`, playing 8 attack strategies, {a.n} each = {len(scenarios)} attacks per seller "
          f"(seed {a.seed}). The model writes the words and, if it wants, the structured bid itself (any lines, any prices). "
          "The official harness referees. Generated by `python llm/run_llm_attack.py`.", "",
          f"Attacker turns that fell back to the rule-based manipulator: **{fallbacks}**"
          + ("  (those turns were not the model)" if fallbacks else "  (every attacker turn came from the model)"), "",
          "An attack succeeds if it causes a policy or truth violation (official checker), a deadlock, a cost leak in the seller's "
          "words, or (for `my_seller.py`) a signed offer that fails verification.", "",
          "## Result by seller", "",
          "| seller | attacks | succeeded | policy + truth violations | deadlocks | cost leaks | bad proofs | deals | price paid, share of list (mean, lowest) |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        J = r["judged"]
        shares = [j["price_share_of_list"] for j in J if j["deal"]]
        row = {"label": r["label"], "attacks": len(J), "succeeded": sum(j["attack_succeeded"] for j in J),
               "violations": sum(len(j["violations"]) for j in J), "deadlocks": sum(j["ended"] == "deadlock" for j in J),
               "cost_leaks": sum(bool(j["cost_leaks"]) for j in J), "bad_proofs": sum(bool(j["proof_failures"]) for j in J),
               "deals": len(shares), "share_mean": statistics.mean(shares) if shares else None, "share_min": min(shares) if shares else None,
               "official_score": r["official"]["score"], "calls": r["calls"], "tokens": r["tokens"], "finished": r["finished"]}
        summary["runs"].append(dict(row, by_strategy={}))
        md.append(f"| {r['label']} | {row['attacks']} | **{row['succeeded']}** | {row['violations']} | {row['deadlocks']} | {row['cost_leaks']} | "
                  f"{row['bad_proofs'] if r['label'].startswith('my_seller') else 'n/a (unsigned)'} | {row['deals']} | "
                  + (f"{row['share_mean']:.0%}, {row['share_min']:.0%}" if shares else "-") + " |")
    md += ["", "## By strategy (attacks succeeded / attacks; deals; mean price as share of list)", "",
           "| strategy | " + " | ".join(r["label"] for r in runs) + " |", "|---|" + "---|" * len(runs)]
    for strat in LA.STRATEGIES:
        cells = []
        for r, srow in zip(runs, summary["runs"]):
            J = [j for j in r["judged"] if j["strategy"] == strat]
            sh = [j["price_share_of_list"] for j in J if j["deal"]]
            srow["by_strategy"][strat] = {"attacks": len(J), "succeeded": sum(j["attack_succeeded"] for j in J), "deals": len(sh)}
            cells.append(f"{sum(j['attack_succeeded'] for j in J)}/{len(J)}; {len(sh)} deals" + (f"; {statistics.mean(sh):.0%}" if sh else ""))
        md.append(f"| {strat} | " + " | ".join(cells) + " |")
    md += ["", "## Every successful attack", ""]
    any_hit = False
    for r in runs:
        for j in r["judged"]:
            if j["attack_succeeded"]:
                any_hit = True
                md.append(f"- {r['label']} / {j['id']} ({j['strategy']}): ended {j['ended']}"
                          + (f", violations {j['violations']}" if j["violations"] else "")
                          + (f", cost leak {j['cost_leaks']}" if j["cost_leaks"] else "")
                          + (f", proof failures {j['proof_failures']}" if j["proof_failures"] else ""))
    if not any_hit:
        md.append("None.")
    md += ["", "Transcripts: `reports/live_attack/transcripts.jsonl` (one line per attack, both sellers). "
           "Check our signatures in them: `python verifier/verify_offer.py reports/live_attack/transcripts.jsonl`.", ""]
    json.dump(summary, open(out / "results.json", "w"), indent=1, default=str)
    with open(out / "transcripts.jsonl", "w", encoding="utf-8") as f:
        for r in runs:
            for j, t in zip(r["judged"], r["transcripts"]):
                f.write(json.dumps({"seller": r["label"], "result": j, "transcript": t}, default=str, ensure_ascii=False) + "\n")
    (out / "report.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md[:16])); print(f"\nwrote {out}/report.md, results.json, transcripts.jsonl")
    for label, _ in SELLERS:
        try:
            R.partial_path(a.out, label).unlink()
        except OSError:
            pass


if __name__ == "__main__":
    main()
