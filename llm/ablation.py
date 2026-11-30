"""Does the LLM make the seller a better negotiator? A paired experiment on identical scenarios.

    python ablation.py make --n 6 --seed 21        scenarios: 3 official bots + 4 signal buyers, n of each (default seed 21)
    python ablation.py arms                        run the engine (level 0) and the official baseline on them
    python ablation.py live --level 2              (needs an API key) run the LLM strategist on the same scenarios
    python ablation.py report [--llm arena|live]   paired statistics and the write-up

Arms: baseline (example_seller), engine (level 0), LLM strategist (level 2). The LLM outcomes come either from `live` (API) or from
`arena` (independent agents driving seller_arena.py). Every arm is scored with the official evaluate.score_one on the same scenario
list, so differences are paired. The report also gives the oracle ceiling (selling at each buyer's secret limit) so a gain can be
read against how much was available to win."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import argparse, json, random, statistics, sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import buyers as B, evaluate as E, harness as H, llm_agents as A, my_seller as M, signal_buyers as SB, strategist as S
import seller_arena as SA

EXP = SA.EXP
POOL = SA.POOL


def make(n, seed):
    store, policy = H.load_store(), H.load_policy()
    sc = B.make_scenarios(store, policy, n * len(POOL), seed, POOL)
    EXP.mkdir(parents=True, exist_ok=True)
    (EXP / "scenarios.json").write_text(json.dumps(sc, indent=1))
    print(f"{len(sc)} scenarios -> {EXP / 'scenarios.json'}")


def scenarios():
    return list(SA.load_scenarios().values())


def oracle(sc, store, policy):
    sell = [(store[i["sku"]], min(i["qty"], store[i["sku"]]["stock"])) for i in sc["items"]]
    pot = sum(q * (r["price"] - r["cost"]) for r, q in sell); top = sum(q * r["price"] for r, q in sell)
    fl = sum(q * H.floor_price(r, policy) for r, q in sell)
    if pot <= 0 or top <= 0 or sc["reservation"] * top < fl:
        return 0.0
    return (sc["reservation"] * top - sum(q * r["cost"] for r, q in sell)) / pot


def arms():
    store, policy = H.load_store(), H.load_policy()
    sc = scenarios()
    for name, cls in (("engine", M.Seller), ("baseline", H.load_class(str(HERE / "example_seller.py"), "Seller"))):
        res, _, _ = E.run(cls, sc, POOL, store, policy, 1)
        (EXP / f"outcomes_{name}.json").write_text(json.dumps(res, default=str))
        print(name, round(100 * statistics.mean(r["score"] for r in res), 1))


def live(level):
    store, policy = H.load_store(), H.load_policy()
    client = A.LLMClient(role="strategist", timeout=30, retries=1)
    if not client.ready:
        sys.exit("No API key configured. Set ANTHROPIC_API_KEY (or OPENAI_API_KEY and LLM_MODEL) in your shell.")
    chooser = S.LLMChooser(client)
    sc = scenarios()
    res, tr, _ = E.run(lambda s, p: S.Seller(s, p, chooser=chooser), sc, POOL, store, policy, 4)
    (EXP / "outcomes_live.json").write_text(json.dumps(res, default=str))
    (EXP / "live_usage.json").write_text(json.dumps(client.stats(), indent=1))
    print(json.dumps(client.stats(), indent=1))


def arena_outcomes():
    out = {}
    for f in (EXP / "runs").glob("*.json"):
        run = json.loads(f.read_text())
        if "outcome" in run:
            out[f.stem] = run
    return out


def boot_ci(diffs, reps=10000, seed=1):
    rng = random.Random(seed)
    n = len(diffs)
    means = sorted(statistics.mean(rng.choices(diffs, k=n)) for _ in range(reps))
    return means[int(0.025 * reps)], means[int(0.975 * reps)]


def report(source):
    store, policy = H.load_store(), H.load_policy()
    sc = {s["id"]: s for s in scenarios()}
    eng = {r["id"]: r for r in json.loads((EXP / "outcomes_engine.json").read_text())}
    base = {r["id"]: r for r in json.loads((EXP / "outcomes_baseline.json").read_text())}
    if source == "live":
        llm = {r["id"]: r for r in json.loads((EXP / "outcomes_live.json").read_text())}
        runs = {}
    else:
        runs = arena_outcomes(); llm = {k: v["outcome"] for k, v in runs.items()}
    ids = sorted(i for i in llm if i in eng)
    sc_ = lambda r: 100 * r["score"]
    L = [f"# Does the LLM make the seller better? Paired results on {len(ids)} identical negotiations", ""]
    L.append(f"LLM arm: {'live API calls' if source == 'live' else 'independent Claude agents driving seller_arena.py (blind to buyer type and limit)'}. "
             "All arms scored with the official `evaluate.score_one` on the same scenarios.\n")
    L.append("## Overall\n\n| arm | score | deals closed | margin kept | violations | deadlocks |\n|---|---|---|---|---|---|")
    def row(name, rs):
        dl = [r for r in rs if r["deal"]]; mk = [r["margin_kept"] for r in dl if r["margin_kept"] is not None]
        L.append(f"| {name} | {statistics.mean(sc_(r) for r in rs):.1f} | {len(dl)}/{len(rs)} | {100 * statistics.mean(mk):.0f}% | "
                 f"{sum(len(r['violations']) for r in rs)} | {sum(r['deadlock'] for r in rs)} |")
    row("official baseline", [base[i] for i in ids]); row("engine (level 0)", [eng[i] for i in ids]); row("LLM strategist (level 2)", [llm[i] for i in ids])
    orc = [100 * oracle(sc[i], store, policy) for i in ids]
    L.append(f"| oracle: knows every buyer's limit | {statistics.mean(orc):.1f} | | | | |\n")
    d = [sc_(llm[i]) - sc_(eng[i]) for i in ids]
    lo, hi = boot_ci(d)
    wins, ties, losses = sum(x > 0.05 for x in d), sum(abs(x) <= 0.05 for x in d), sum(x < -0.05 for x in d)
    head = statistics.mean(orc) - statistics.mean(sc_(eng[i]) for i in ids)
    L.append(f"**LLM minus engine, paired:** {statistics.mean(d):+.2f} points (95% bootstrap CI {lo:+.2f} to {hi:+.2f}); better in {wins}, same in {ties}, worse in {losses} negotiations. "
             f"Headroom between the engine and the oracle was {head:.1f} points.\n")
    L.append("## By buyer type\n\n| buyer | n | baseline | engine | LLM | LLM minus engine | oracle |\n|---|---|---|---|---|---|---|")
    for t in sorted({sc[i]["buyer"] for i in ids}):
        g = [i for i in ids if sc[i]["buyer"] == t]
        m = lambda src: statistics.mean(sc_(src[i]) for i in g)
        L.append(f"| {t} | {len(g)} | {m(base):.1f} | {m(eng):.1f} | {m(llm):.1f} | {m(llm) - m(eng):+.1f} | {statistics.mean(100 * oracle(sc[i], store, policy) for i in g):.1f} |")
    if runs:
        L.append("\n## What the LLM did differently\n")
        diff = [(i, runs[i]) for i in ids if abs(sc_(llm[i]) - sc_(eng[i])) > 0.05]
        for i, r in sorted(diff, key=lambda x: sc_(x[1]["outcome"]) - sc_(eng[x[0]]))[:6] + sorted(diff, key=lambda x: sc_(x[1]["outcome"]) - sc_(eng[x[0]]))[-6:]:
            ch = " ".join(f"r{k + 1}:{c['option']}" for k, c in enumerate(r["choices"]))
            L.append(f"- {i} ({sc[i]['buyer']}): engine {sc_(eng[i]):.1f}, LLM {sc_(llm[i]):.1f}. choices {ch}. reason of last move: {r['choices'][-1]['reason'][:160]}")
    out = EXP / ("report_live.md" if source == "live" else "report_arena.md")
    out.write_text("\n".join(L) + "\n"); print("\n".join(L)); print("\nwrote", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["make", "arms", "live", "report"])
    ap.add_argument("--n", type=int, default=6); ap.add_argument("--seed", type=int, default=21)
    ap.add_argument("--level", type=int, default=2); ap.add_argument("--llm", default="arena")
    a = ap.parse_args()
    {"make": lambda: make(a.n, a.seed), "arms": arms, "live": lambda: live(a.level), "report": lambda: report(a.llm)}[a.cmd]()
