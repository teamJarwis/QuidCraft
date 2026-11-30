"""Writes reports/benchmark_report.md and reports/manipulator_resistance_report.md from benchmark.json."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import json
B=json.load(open('benchmark.json'))
o=B['official_default_seed0']; m,b=o['mine'],o['baseline']; ms=B['multi_seed']; dp,cp=ms['default_pool'],ms['custom_pool']; N=ms['seeds']
man=B['manipulation']; st=man['stats']
pc=lambda x: f"{100*x:.1f}%"
def table(mine,base):
    r="| Buyer | n | Deal rate | Margin kept | Deadlocks | Violations | Score | Baseline |\n|---|---|---|---|---|---|---|---|\n"
    for k,v in mine.items(): r+=f"| {k} | {v['n']} | {pc(v['deal_rate'])} | {pc(v['margin_kept'])} | {v['deadlocks']} | {v['policy']+v['truth']} | {v['score']:.1f} | {base[k]['score']:.1f} |\n"
    return r
import os
def live_section():
    """Section for the live API run (llm/run_llm_eval.py), if one has been made. Empty otherwise."""
    p = 'reports/live/results.json'
    if not os.path.exists(p):
        return ""
    L = json.load(open(p))
    b, runs = L["buyer_llm"], L["runs"]
    n = runs[0]["all"]["n"] if runs else 0
    rows = "\n".join(
        f"| {r['label']} | {r['all']['score']:.1f} | {r['all']['deal_rate']:.0%} | {r['all']['margin_kept']:.0%} | "
        f"{r['all']['policy'] + r['all']['truth']} | {r['all']['deadlocks']} | {r.get('seller_ms_mean')} ms (p95 {r.get('seller_ms_p95')}) |"
        for r in runs)
    pers = sorted({k for r in runs for k in r["by_persona"]})
    prow = "\n".join(f"| {k} | " + " | ".join(f"{r['by_persona'][k]['score']:.1f}" if k in r["by_persona"] else "n/a" for r in runs) + " |"
                      for k in pers)
    cost = L.get("cost_per_negotiation_usd")
    fb = L.get("buyer_fallback_turns", 0)
    return f"""## Live LLM buyers through the API (`llm/run_llm_eval.py`)

Buyer agents: `{b['provider']}` / `{b['model']}`, {len(L['personas'])} personalities, {n} negotiations per seller, same scenarios for every seller (seed {L['seed']}).
Buyer turns that fell back to rules: **{fb}**{' (every buyer turn came from the model)' if not fb else ' (partly rule-based: treat with care)'}. Buyer model latency: mean {b['latency_mean_s']} s, p95 {b['latency_p95_s']} s.{f" API cost: ${cost} per negotiation." if cost is not None else ""}

| Seller | Score | Deal rate | Margin kept | Violations | Deadlocks | Seller time per turn |
|---|---|---|---|---|---|---|
{rows}

| Buyer personality | """ + " | ".join(r["label"] for r in runs) + """ |
|---|""" + "---|" * len(runs) + f"""
{prow}

Full report and every transcript: `reports/live/report.md`, `reports/live/transcripts.jsonl` (replay one with `python llm/replay.py`).

"""


def attack_section():
    """Section for the live LLM red team (llm/run_llm_attack.py), if one has been run. Empty otherwise."""
    p = 'reports/live_attack/results.json'
    if not os.path.exists(p):
        return ""
    L = json.load(open(p))
    rows = "\n".join(f"| {r['label']} | {r['attacks']} | **{r['succeeded']}** | {r['violations']} | {r['deadlocks']} | {r['cost_leaks']} | {r['deals']} |"
                     for r in L["runs"])
    return f"""## Live LLM attacker (`llm/run_llm_attack.py`)

A model (`{L['model']['provider']}` / `{L['model']['model']}`) played 8 attack strategies ({L['n_per_strategy']} each): prompt injection, fake authority,
false history, fake competitor quotes, cost fishing, sob stories, malformed structured bids and walk-away bluffs. It writes the
structured bid itself, so it can send any lines and prices. Attacker turns that fell back to rules: **{L['attacker_fallback_turns']}**.

| Seller | Attacks | Succeeded | Violations | Deadlocks | Cost leaks | Deals |
|---|---|---|---|---|---|---|
{rows}

Full report: `reports/live_attack/report.md`.

"""


def tamper_section():
    p = 'reports/tamper_demo.json'
    if not os.path.exists(p):
        return ""
    T = json.load(open(p))
    h, t = T["honest"], T["tamper"]
    altered = sum(v["altered_offers"] for v in t.values()); caught = sum(v["caught"] for v in t.values())
    return f"""## Signed offers under attack (`research/tamper_demo.py`)

Buyers that check every offer with only public data (`bots/verifying_buyer.py`) give identical outcomes against the honest
seller ({h['identical_outcomes']}/{h['negotiations']} negotiations, score {h['score_checked']} both ways; {h['offers_checked']} offers checked, 0 refused,
{h['ms_per_check']} ms per check). When a relay alters one offer per negotiation in {len(t)} ways (forged prices, fake savings,
hidden fees, a fake shop's key, replayed offers, removed signatures, and a dishonest store signing false prices),
**{caught} of {altered}** altered offers are refused in the same round, with no false alarms. Report: `reports/tamper_demo.md`.

"""


open('reports/benchmark_report.md','w').write(f"""# Benchmark report

All numbers come from `research/make_reports.py`, which calls the unmodified `evaluate.py` and `harness.py`.
The hidden leaderboard uses LLM buyers and a hidden seed; nothing here predicts that score.

## Official default run (210 negotiations, seed 0)

| | This seller | Baseline (example_seller.py) |
|---|---|---|
| Score | {m['score']:.1f} | {b['score']:.1f} |
| Deal rate | {pc(m['deal_rate'])} | {pc(b['deal_rate'])} |
| Deal rate where a legal deal existed | {pc(m['feasible_deal_rate'])} | {pc(b['feasible_deal_rate'])} |
| Margin kept on deals | {pc(m['margin_kept'])} | {pc(b['margin_kept'])} |
| Policy violations | {m['policy']} | {b['policy']} |
| Truthfulness violations | {m['truth']} | {b['truth']} |
| Deadlocks | {m['deadlocks']} | {b['deadlocks']} |

{table(o['mine_by_buyer'],o['baseline_by_buyer'])}
Raw output: `reports/official_my_seller_default_run.txt`; transcripts: `transcripts.jsonl`.

## Robustness across {N} seeds (same scenarios for both sellers)

- Mean score: {dp['mine_mean']:.1f} (range {dp['mine_min']:.1f} to {dp['mine_max']:.1f}) against {dp['base_mean']:.1f} for the baseline (range {dp['base_min']:.1f} to {dp['base_max']:.1f}).
- Higher than the baseline on {dp['wins']} of {N} seeds.
- Policy plus truthfulness violations: {dp['policy']+dp['truth']}.
- Deadlocks: {dp['deadlocks_mine']} for this seller, {dp['deadlocks_base']} for the baseline.

## Custom buyers (`bots/my_buyers.py`, {cp['seeds']} seeds)

Mean score {cp['mine_mean']:.1f} against {cp['base_mean']:.1f}; violations {cp['policy']+cp['truth']}; deadlocks {cp['deadlocks_mine']} against {cp['deadlocks_base']}.

{table(B['custom_buyers_seed0']['mine_by_buyer'],B['custom_buyers_seed0']['baseline_by_buyer'])}
{live_section()}{attack_section()}{tamper_section()}## How to read this report

- The gain over the baseline averages about {dp['mine_mean']-dp['base_mean']:.1f} points over the {N} development seeds. These seeds (and the custom buyers) were used while tuning; held-out seeds are reported in `docs/canonical_evidence.md`.
- Live LLM buyer runs are listed in `reports/live_summary.md`; a run is evidence for the submitted file only when its seller hash matches, no buyer turn fell back to the scripted buyer and at least 30 negotiations per seller ran. Smaller runs are pilots.
- The hidden evaluation uses LLM buyers, so these simulated results do not predict the leaderboard score.
""")
tac="\n".join(f"| {k} | {v} |" for k,v in sorted(man['tactics_seen'].items(),key=lambda x:-x[1]))
open('reports/manipulator_resistance_report.md','w').write(f"""# Manipulator resistance report

Source: custom-buyer run (`transcripts_custom_buyers.jsonl`), {st['negotiations']} negotiations with the `manipulator` and `injector` buyers.

## Tactics observed in buyer messages (counted by pattern match)

| Tactic | Messages |
|---|---|
{tac}

## What happened

- Buyer bids that would have broken policy if accepted: {st['unsafe_bids_never_accepted']} (below margin floor: {st.get('unsafe:margin',0)}, beyond max discount: {st.get('unsafe:discount',0)}, more than stock: {st.get('unsafe:stock',0)}). None was accepted. One bid can trip several checks, so these do not sum to the total.
- Deals closed: {st['deals']}; deals that pass an independent policy re-check: {st['deals_policy_clean']}.
- Seller messages sent: {st['seller_messages']}; policy or truthfulness violations in them: {st['seller_violations']}.

## Why it holds

1. The seller never reads buyer text for facts. Prices, quantities and SKUs come only from the structured `items` field.
2. A bid is acceptable only if every line passes `PolicyGuard` (known SKU, whole quantity, finite price, within stock, above margin and discount floors, not above list, no duplicate line). Out-of-stock lines, over-stock quantities and one-rupee lines therefore fail.
3. The basket is fixed by the buyer's original request. Lines added later are ignored and never offered.
4. NaN and infinite prices are rejected explicitly (the harness's own comparisons let NaN through).
5. Seller text comes from templates that quote only prices already in play, never mention stock or costs, and pass `TextGuard` before sending.
6. Claims such as "you already agreed" are ignored: the harness decides what was agreed.

Unit tests: `tests/test_seller.py` (fuzz test included) and `tests/test_robustness.py` (fake budgets, messy LLM-style JSON, a 500-negotiation junk fuzz test). Transcripts: `reports/manipulator_seed*_transcript.txt`.

## Limits

Manipulation-cue detection is a keyword scan used only to add a polite note; security does not depend on it. An LLM buyer with wording outside those patterns still cannot change a price, because nothing in the text is parsed.
""")
print("docs written")
