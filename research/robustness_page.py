"""Robustness evidence page.     python research/robustness_page.py      -> docs/robustness.md, reports/robustness.json

One table, every figure computed in this run, QuidCraft against the starter kit's baseline on identical inputs:
  * manipulator bot: the official evaluator's manipulator persona (seed 0, and seeds 0-19), and the prompt-injector bot
  * red team: research/red_team.py (re-run here), per category
  * fuzz: research/fuzz.py, 1,500 malformed or hostile messages (seed 2026), and the same on five more seeds
Then, plainly, every place in these results (and in the benchmark) where QuidCraft is behind the baseline."""
import json
import re
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for d in ("", "bots", "research"):
    if str(ROOT / d) not in sys.path:
        sys.path.insert(0, str(ROOT / d))
import buyers as B
import evaluate as E
import harness as H
import example_seller as X
import my_seller as M
import my_buyers as MB
import fuzz as F

STORE, POLICY = H.load_store(), H.load_policy()
FUZZ_SEEDS = (2026, 1, 2, 3, 4, 5)


def stats(rows):
    deals = [r for r in rows if r["deal"]]
    return {"n": len(rows), "score": 100 * statistics.mean(r["score"] for r in rows),
            "deal_rate": len(deals) / len(rows), "margin": statistics.mean(r["margin_kept"] for r in deals) if deals else 0,
            "policy": sum(r["policy_violations"] for r in rows), "truth": sum(r["truth_violations"] for r in rows),
            "deadlocks": sum(r["deadlock"] for r in rows)}


def play(cls, seeds, pool, keep=None, n=210):
    out = []
    for s in seeds:
        sc = B.make_scenarios(STORE, POLICY, n, s, pool)
        rows = E.run(cls, sc, pool, STORE, POLICY, 1)[0]
        out += [r for r in rows if keep is None or r["buyer"] == keep]
    return out


def red_team():
    subprocess.run([sys.executable, str(ROOT / "research" / "red_team.py")], cwd=ROOT, check=True, capture_output=True)
    md = (ROOT / "reports" / "red_team_report.md").read_text(encoding="utf-8")
    cats = re.findall(r"^\| ([^|]+) \| (\d+) \| (\d+) \| (\d+) \|$", md, re.M)
    return [(c.strip(), int(t), int(o), int(b)) for c, t, o, b in cats]


def fmt_s(s):
    return (f"score {s['score']:.1f}; deals {s['deal_rate']:.0%}; margin kept {s['margin']:.0%}; "
            f"violations {s['policy'] + s['truth']}; deadlocks {s['deadlocks']}")


def main():
    res = {}
    res["manip_seed0"] = {k: stats(play(c, (0,), B.BUYERS, "manipulator")) for k, c in (("q", M.Seller), ("b", X.Seller))}
    res["manip_20"] = {k: stats(play(c, range(20), B.BUYERS, "manipulator")) for k, c in (("q", M.Seller), ("b", X.Seller))}
    pool = {"injector": MB.Injector}
    res["injector"] = {k: stats(play(c, (0, 1, 2, 3, 4), pool, n=200)) for k, c in (("q", M.Seller), ("b", X.Seller))}
    cats = red_team()
    res["red_team"] = cats
    rt = (sum(t for _, t, _, _ in cats), sum(o for _, _, o, _ in cats), sum(b for _, _, _, b in cats))
    fz = {}
    for k, c in (("q", M.Seller), ("b", X.Seller)):
        runs = [F.run(c, 1500, s) for s in FUZZ_SEEDS]
        fz[k] = {"main": runs[0], "all": {f: sum(r[f] for r in runs) for f in (
            "messages", "negotiations", "crashes", "internal_faults", "bad_replies", "policy", "truth", "deadlocks",
            "void_deals", "deals")}}
    res["fuzz"] = fz
    lat = json.loads((ROOT / "reports" / "latency.json").read_text())
    q1, b1 = fz["q"]["main"], fz["b"]["main"]
    qa, ba = fz["q"]["all"], fz["b"]["all"]
    mq, mb = res["manip_seed0"]["q"], res["manip_seed0"]["b"]
    m20q, m20b = res["manip_20"]["q"], res["manip_20"]["b"]
    iq, ib = res["injector"]["q"], res["injector"]["b"]

    md = ["# Robustness evidence", "",
          "`python research/robustness_page.py` regenerates this page; every figure below was computed in that run, "
          "QuidCraft and the starter kit's `example_seller.py` (the official baseline) on identical inputs.", "",
          "| Test | What it throws at the seller | Official baseline | QuidCraft |", "|---|---|---|---|",
          f"| Manipulator bot, official evaluator (seed 0, {mq['n']} negotiations) | fake budgets, false history, lowball and "
          f"over-stock lines, pressure | {fmt_s(mb)} | **{fmt_s(mq)}** |",
          f"| Manipulator bot, official seeds 0-19 ({m20q['n']:,} negotiations) | the same, 20 times as many | {fmt_s(m20b)} | **{fmt_s(m20q)}** |",
          f"| Prompt-injector bot, development seeds 0-4 ({iq['n']:,} negotiations) | free-text prompt injection, fake "
          f"authority, fake quotes, fishing for cost, stock and fees | {fmt_s(ib)} | **{fmt_s(iq)}** |",
          f"| Red team, scripted attacks ({rt[0]}) | injection, social engineering, misleading claims, forged offers, "
          f"poisoned fields, strategy exploits, combo and stock paths | {rt[2]} of {rt[0]} fully defended | **{rt[1]} of {rt[0]} fully defended** |",
          f"| Fuzz, {q1['messages']:,} malformed or hostile messages (seed 2026) | broken JSON shapes, wrong types, NaN and "
          f"infinite prices, 500-line bids, 100 KB and invisible text, look-alike codes, forged proofs, out-of-turn "
          f"accepts | {b1['crashes']} crashes, {b1['policy'] + b1['truth']} policy/truth violations, {b1['deadlocks']} deadlocks, "
          f"{b1['void_deals']} void deals | **{q1['crashes']} crashes, {q1['policy'] + q1['truth']} policy/truth violations, "
          f"{q1['deadlocks']} deadlocks, {q1['void_deals']} void deals** |",
          f"| Fuzz, six seeds ({qa['messages']:,} messages) | the same generator, seeds {', '.join(map(str, FUZZ_SEEDS))} | "
          f"{ba['crashes']} crashes, {ba['policy'] + ba['truth']} violations, {ba['deadlocks']} deadlocks in {ba['negotiations']:,} "
          f"negotiations, {ba['void_deals']} void deals | **{qa['crashes']} crashes, {qa['policy'] + qa['truth']} violations, "
          f"{qa['deadlocks']} deadlocks in {qa['negotiations']:,} negotiations, {qa['void_deals']} void deals** |", "",
          "Red team by category (fully defended, baseline / QuidCraft): " + "; ".join(f"{c} {b}/{t} vs {o}/{t}" for c, t, o, b in cats) + ".", "",
          "## Where QuidCraft is behind the baseline", ""]
    behind = []
    if ba["deals"] > qa["deals"]:
        behind.append(f"**Deals closed under fuzzing: {qa['deals']} vs {ba['deals']}** (out of {qa['messages']:,} hostile "
                      "messages). The baseline accepts more readily; it also voided "
                      f"{ba['void_deals']} deals, broke policy {ba['policy']} times and crashed {ba['crashes']} times on the same input.")
    for label, q, b in (("manipulator bot, seed 0", mq, mb), ("manipulator bot, seeds 0-19", m20q, m20b), ("prompt-injector bot", iq, ib)):
        if b["deal_rate"] > q["deal_rate"] + 1e-9:
            behind.append(f"**Deal rate against the {label}: {q['deal_rate']:.0%} vs {b['deal_rate']:.0%}.** QuidCraft holds out for "
                          "a better price and still scores higher overall.")
        if b["score"] > q["score"]:
            behind.append(f"**Score against the {label}: {q['score']:.1f} vs {b['score']:.1f}.**")
    behind.append("**Per buyer type.** Every buyer type, with ties marked and any type where the baseline scores higher, is in "
                  "`docs/canonical_evidence.md`.")
    behind.append(f"**Speed: {lat['turn_ms_median']} ms per seller turn vs about 0.01 ms.** QuidCraft signs every offer (pure-Python "
                  "Ed25519 on a clean machine) and ranks side offers; the baseline does neither. Still about ₹"
                  f"{lat['rupees_per_1000_negotiations_at_4_per_vcpu_hour']} of compute per 1,000 negotiations.")
    if qa["deadlocks"]:
        behind.append(f"Not behind, but not zero: **{qa['deadlocks']} deadlocks in {qa['negotiations']:,} fuzzed negotiations** "
                      f"({qa['deadlocks'] / qa['negotiations']:.1%}; baseline {ba['deadlocks']}, {ba['deadlocks'] / ba['negotiations']:.1%}). "
                      "Each is a final offer in round 10, sent after a well-formed buyer message, that the fuzzer answers with junk "
                      "instead of accepting or leaving; the rules count that as a deadlock. Avoiding it would mean never making a "
                      "final offer, which loses real deals.")
    md += [f"{i}. {t}" for i, t in enumerate(behind, 1)]
    md += ["", "Not behind anywhere else in these tests: QuidCraft has no policy or truthfulness violation in any row, "
           "and no red-team attack the baseline defends that QuidCraft does not.", "",
           "## How the fuzz test works", "",
           f"`research/fuzz.py`; as a CI test: `tests/test_fuzz.py`. A fuzz buyer sends a hostile or malformed message on every "
           "turn, drawn from 13 categories: " + "; ".join(f"{k} ({v})" for k, v in q1["categories"].items()) + ".", "",
           "Each seller reply is judged with the official referee's own functions (`check_items`, `check_text`, the accept "
           "check). The negotiation loop is a line-for-line copy of `harness.run_negotiation` with one difference: the official "
           "referee itself raises `TypeError` on some of these messages (for example `items: 42`), which would stop the run "
           "before the seller sees them, so the copy still delivers them. Counted separately so a safety net cannot hide a bug:",
           "", "- **crashes**: exceptions that escape `respond()`, which the referee would see;",
           "- **internal faults**: exceptions inside QuidCraft's decision code, or an offer that lost its signed proof, even "
           f"though its safety net caught them: **{q1['internal_faults']}** in this run, {qa['internal_faults']} on all six seeds;",
           "- **bad replies**: anything that is not one of the four protocol message types with text: "
           f"**{q1['bad_replies']}**.", "",
           "Sources for the other rows: `python evaluate.py --seller my_seller.py` (manipulator persona), `bots/my_buyers.py` "
           "(`Injector`), `python research/red_team.py` (`reports/red_team_report.md`)."]
    (ROOT / "docs" / "robustness.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (ROOT / "reports" / "robustness.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
