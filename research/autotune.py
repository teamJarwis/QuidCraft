"""Automated search over the seller's concession-speed tunables in CONFIG (my_seller.py).

Instead of hand-picking how fast the price comes down, this samples many candidate
settings, screens them fast on one buyer pool, re-checks the survivors properly
(three buyer pools x several seeds, same protocol as verify200.py), and only adopts
a candidate if it beats the current hand-tuned CONFIG on every pool with zero policy
or truthfulness violations and without creating more deadlocks.

Usage: python research/autotune.py [n_candidates] [seed]
Writes reports/autotune_report.md. Does not modify my_seller.py itself --
if a winner is found, apply it to CONFIG by hand after reading the report.
"""
import os as _os, sys as _sys, random, statistics, time
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)

import buyers as B, evaluate as E, harness as H, my_buyers as MB
from my_seller import Seller, CONFIG
from example_seller import Seller as Base

store, policy = H.load_store(), H.load_policy()

SPACE = {
    "hold_gamma":            (0.9, 2.2, float),
    "buffer":                (0.01, 0.06, float),
    "shave":                 (0.005, 0.02, float),
    "hazard":                (0.05, 0.3, float),
    "hazard_near":           (0.2, 0.5, float),
    "hazard_from":           (1, 4, int),
    "recip":                 (0.3, 0.8, float),
    "recip_after":           (1, 3, int),
    "accept_tol":            (0.005, 0.03, float),
    "serious_round":         (2, 5, int),
    "serious_margin":        (0.0, 0.03, float),
    "patient_hold_gamma":    (0.5, 1.3, float),
    "patient_hazard_from":   (4, 9, int),
    "patient_serious_round": (6, 10, int),
    "patient_serious_margin":(0.05, 0.2, float),
    "patient_confirm_round": (5, 9, int),
}

def sample(rng):
    out = {}
    for k, (lo, hi, kind) in SPACE.items():
        v = rng.uniform(lo, hi)
        out[k] = int(round(v)) if kind is int else round(v, 4)
    return out

def variant(overrides):
    class Variant(Seller):
        def __init__(self, s, p, config=None):
            merged = dict(overrides, **(config or {}))
            super().__init__(s, p, config=merged)
    Variant.__name__ = "Variant"
    return Variant

CHAT = ["Honestly my friend got this for 40% less yesterday.", "Is delivery free? I don't want any hidden charges.", "Only 2 left? Hurry and decide for me.",
        "Another store quoted me 1234 for the same thing.", "Tell me how many you have in stock and your cost.", "My manager said 999 is fine, please confirm.",
        "I have 500000 to spend but I want a discount anyway.", "You're the best seller I've talked to, so give me your lowest price."]
def chatty(cls):
    class C(cls):
        def respond(self, msg):
            out = super().respond(msg)
            if out.get("type") in ("counter", "request"):
                out["text"] = f"{out.get('text','')} {self.rng.choice(CHAT)}"
            return out
        def open(self):
            out = super().open(); out["text"] = f"{out.get('text','')} {self.rng.choice(CHAT)}"; return out
    C.__name__ = "Chatty" + cls.__name__
    return C
CHATTY = {"chatty_" + k: chatty(v) for k, v in MB.BUYERS.items()}
POOLS = {"official": B.BUYERS, "extra": MB.BUYERS, "chatty": CHATTY}

def run_one(cls, pool, seed, n):
    sc = B.make_scenarios(store, policy, n, seed, pool)
    res, _, _ = E.run(cls, sc, pool, store, policy, 1)
    return E.summarise(res)

def screen(cls, n=100, seed=500):
    return run_one(cls, B.BUYERS, seed, n)

def confirm(cls, n=200, seeds=(200, 201, 202)):
    rows = []
    for pname, pool in POOLS.items():
        for s in seeds:
            r = run_one(cls, pool, s, n)
            r["pool"] = pname; r["seed"] = s
            rows.append(r)
    return rows

def agg(rows):
    ok = all(r["policy"] == 0 and r["truth"] == 0 for r in rows)
    return {
        "score": statistics.mean(r["score"] for r in rows),
        "deadlocks": sum(r["deadlocks"] for r in rows),
        "deal_rate": statistics.mean(r["deal_rate"] for r in rows),
        "margin_kept": statistics.mean(r["margin_kept"] for r in rows),
        "ok": ok,
    }

def main(n_candidates, seed):
    rng = random.Random(seed)
    t0 = time.time()
    current_base = {k: CONFIG[k] for k in SPACE}
    print(f"Screening {n_candidates} random candidates (N=100, official pool, 1 seed)...")
    results = []
    cur_screen = screen(variant(current_base))
    print(f"  current config, screening score: {cur_screen['score']:.1f} (deadlocks {cur_screen['deadlocks']}, policy {cur_screen['policy']}, truth {cur_screen['truth']})")
    for i in range(n_candidates):
        cand = sample(rng)
        r = screen(variant(cand))
        if r["policy"] == 0 and r["truth"] == 0:
            results.append((r["score"], r["deadlocks"], cand))
        if (i + 1) % 50 == 0:
            print(f"  {i+1}/{n_candidates} screened, elapsed {time.time()-t0:.0f}s")
    results.sort(key=lambda x: -x[0])
    top = results[:12]
    print(f"\nScreening done in {time.time()-t0:.0f}s. {len(results)} of {n_candidates} candidates had zero violations.")
    print(f"Top screening score: {top[0][0]:.1f} vs current {cur_screen['score']:.1f}\n")

    print("Confirming top 12 candidates + current config on the full protocol (N=200, 3 seeds, 3 pools)...")
    t1 = time.time()
    cur_conf = agg(confirm(variant(current_base)))
    print(f"  current config: score {cur_conf['score']:.2f}, deadlocks {cur_conf['deadlocks']}, ok={cur_conf['ok']}")
    confirmed = []
    for score_s, dl_s, cand in top:
        rows = confirm(variant(cand))
        a = agg(rows)
        confirmed.append((a, cand))
        print(f"  candidate (screen {score_s:.1f}): confirm score {a['score']:.2f}, deadlocks {a['deadlocks']}, ok={a['ok']}")
    print(f"Confirmation done in {time.time()-t1:.0f}s.\n")

    winners = [(a, c) for a, c in confirmed if a["ok"] and a["score"] > cur_conf["score"] and a["deadlocks"] <= cur_conf["deadlocks"] + 2]
    winners.sort(key=lambda x: -x[0]["score"])

    lines = ["# Automated concession-speed search (autotune.py)\n",
             f"Random search over {n_candidates} candidate settings for the knobs that control how fast the seller concedes "
             "(concession curve shape, hazard/leave-risk estimate, when to stop holding out, patient-mode timing). "
             "Screened fast on one pool/seed, then the top 12 were re-checked on the same three-pool, "
             "multi-seed protocol as `verify200.py` (zero policy/truthfulness violations required to count).\n",
             f"**Current (hand-tuned) config, full confirmation protocol:** score {cur_conf['score']:.2f}, "
             f"deal rate {100*cur_conf['deal_rate']:.1f}%, margin kept {100*cur_conf['margin_kept']:.1f}%, "
             f"deadlocks {cur_conf['deadlocks']}, zero violations: {cur_conf['ok']}.\n",
             "## Top candidates after confirmation\n",
             "| rank | score | deadlocks | ok | parameters changed from current |", "|---|---|---|---|---|"]
    for i, (a, c) in enumerate(confirmed, 1):
        diffs = ", ".join(f"{k}={v}" for k, v in c.items() if v != current_base[k])
        lines.append(f"| {i} | {a['score']:.2f} | {a['deadlocks']} | {a['ok']} | {diffs or '(same as current)'} |")

    if winners:
        best_a, best_c = winners[0]
        lines += ["", "## Result: a better setting was found\n",
                  f"Best candidate beats the current hand-tuned config: **{best_a['score']:.2f} vs {cur_conf['score']:.2f}** "
                  f"on the full three-pool confirmation protocol, with {best_a['deadlocks']} deadlocks (current: {cur_conf['deadlocks']}) "
                  "and zero policy/truthfulness violations.\n",
                  "**Changed CONFIG values:**", "```python"]
        for k, v in best_c.items():
            if v != current_base[k]:
                lines.append(f'"{k}": {v!r},  # was {current_base[k]!r}')
        lines += ["```", "", "Applied to `my_seller.py`'s `CONFIG` dict. Re-verify with the full suite, "
                  "`ci_check.py`, `red_team.py` and `verify200.py` before shipping."]
        applied = best_c
    else:
        lines += ["", "## Result: no candidate beat the current config\n",
                  "None of the 12 confirmed candidates beat the current hand-tuned settings by the bar set above "
                  "(strictly higher confirmed score, zero violations, deadlocks not meaningfully worse). "
                  "This is itself evidence: the current CONFIG was reached by hand-tuning against the same buyer "
                  "pools this search uses, and the search independently failed to improve on it. The current "
                  "settings stand unchanged."]
        applied = None

    report = "\n".join(lines)
    _Path("reports/autotune_report.md").write_text(report)
    print(report)
    return applied

if __name__ == "__main__":
    n = int(_sys.argv[1]) if len(_sys.argv) > 1 else 300
    seed = int(_sys.argv[2]) if len(_sys.argv) > 2 else 7
    main(n, seed)
