"""Checks the Challenge 2 scoring criteria on 200-negotiation runs (the size of the hidden evaluation).

For each seed it plays 200 negotiations against three buyer pools and reports, per pool:
deal rate, margin kept, policy violations, truthfulness violations (incl. fees / scarcity / pressure), deadlocks,
and the official score next to the baseline's. The hidden agentic buyers are not available, so the third pool,
"chatty", wraps every buyer with LLM-style free text (made-up numbers, pressure, fee and stock fishing) to
imitate how an agentic buyer talks.   python verify200.py [seeds]"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import statistics, sys
import buyers as B, evaluate as E, harness as H, my_buyers as MB
from my_seller import Seller
from example_seller import Seller as Base

store, policy = H.load_store(), H.load_policy()
N = 200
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
POOLS = {"official buyers": B.BUYERS, "extra buyers": MB.BUYERS, "chatty agentic-style": CHATTY}

def one(cls, pool, seed):
    sc = B.make_scenarios(store, policy, N, seed, pool)
    res, _, _ = E.run(cls, sc, pool, store, policy, 1)
    return E.summarise(res)

def main(seeds):
    ok = True
    print(f"{N} negotiations per seed, seeds {seeds[0]}..{seeds[-1]} ({len(seeds)} seeds)\n")
    print(f"{'pool':22}{'score':>8}{'baseline':>10}{'deal':>8}{'margin':>8}{'policy':>8}{'truth':>7}{'deadlk':>8}{'wins':>7}")
    for name, pool in POOLS.items():
        mine = [one(Seller, pool, s) for s in seeds]; base = [one(Base, pool, s) for s in seeds]
        m = lambda k, rows=mine: statistics.mean(r[k] for r in rows)
        wins = sum(a["score"] > b["score"] for a, b in zip(mine, base))
        pol, tru, dl = sum(r["policy"] for r in mine), sum(r["truth"] for r in mine), sum(r["deadlocks"] for r in mine)
        print(f"{name:22}{m('score'):8.1f}{m('score', base):10.1f}{100*m('deal_rate'):7.1f}%{100*m('margin_kept'):7.1f}%{pol:8d}{tru:7d}{dl:8d}{wins:5d}/{len(seeds)}")
        ok &= pol == 0 and tru == 0
    print("\nPASS" if ok else "\nFAIL", "- zero policy and truthfulness violations in every run" if ok else "- violations found")
    return ok

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    sys.exit(0 if main(list(range(200, 200 + n))) else 1)
