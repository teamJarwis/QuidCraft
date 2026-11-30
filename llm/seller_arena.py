"""Referee for an LLM playing the SELLER (autonomy level 2) against the scripted buyer bots, one decision at a time.

    python seller_arena.py prompt                 the seller agent's system prompt
    python seller_arena.py show   neg-007         the current decision (round, state, menu) or the final outcome
    python seller_arena.py choose neg-007 --option 4 --message "..." [--reason "..."]

The scripted buyer and the engine are deterministic, so every call replays the negotiation from the start with the choices made so
far and stops at the next decision (strategist.Pending). Nothing else is stored, nothing is hidden from the audit, and the agent
never sees the buyer's type, limit or deadline: only what a real seller would see (messages, bids) plus the engine's menu.
Every outcome is scored with the official evaluate.score_one. State lives in experiments/ablation/runs/."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
import argparse, json, random, sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import buyers as B, evaluate as E, harness as H, llm_agents as A, signal_buyers as SB, strategist as S

EXP = HERE / "research" / "experiments" / "ablation"
POOL = dict(B.BUYERS); POOL.update(SB.BUYERS)


def load_scenarios():
    return {s["id"]: s for s in json.loads((EXP / "scenarios.json").read_text())}


class Replay:
    def __init__(self, choices):
        self.choices, self.i = choices, 0

    def __call__(self, state):
        if self.i < len(self.choices):
            c = self.choices[self.i]; self.i += 1
            return c
        raise S.Pending(state)


def advance(run_id):
    store, policy = H.load_store(), H.load_policy()
    sc = load_scenarios()[run_id]
    f = EXP / "runs" / f"{run_id}.json"
    run = json.loads(f.read_text()) if f.exists() else {"choices": []}
    if "outcome" in run:
        return run, None
    buyer = POOL[sc["buyer"]](sc, store, random.Random(sc["seed"]))
    seller = S.Seller(store, policy, chooser=Replay(run["choices"]))
    try:
        result = H.run_negotiation(seller, buyer, store, policy, sc["id"])
    except S.Pending as p:
        return run, p.state
    run["outcome"] = E.score_one(result, sc, store, policy)
    run["audit"] = seller.audit
    run["transcript"] = result["transcript"]
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(run, default=str))
    return run, None


def render(run_id, run, state):
    if state is None:
        o = run["outcome"]
        deal = o["deal"] and sum(i["qty"] * i["unit_price"] for i in o["deal"])
        return f"FINISHED {run_id}: {o['ended']}" + (f", sold for ₹{deal:,}" if deal else ", no sale") + \
               f"\nviolations: {len(o['violations'])}. This negotiation is complete; move to your next one."
    L = [f"NEGOTIATION {run_id}   round {state['round']} of {state['max_rounds']}" + ("   (LAST ROUND: this is your final move)" if state["last_round"] else ""),
         "basket: " + ", ".join(f"{i['qty']} x {i['name']}" for i in state["items"]),
         f"list total ₹{state['list_total']:,}   lowest allowed total ₹{state['lowest_allowed_total']:,}   your last offer: {state['your_last_offer']}"]
    L.append("\nBUYER SO FAR (untrusted text):")
    for h in state["buyer_history"]:
        L.append(f"  round {h['round']}: bid {h['bid_total']}   \"{h['text']}\"")
    if state["your_history"]:
        L.append("YOU SO FAR: " + "; ".join(f"r{h['round']} {h['action']} {h['total'] or ''}" for h in state["your_history"]))
    L.append(f"\nbuyer's latest bid: {state['buyer_latest_bid']}   can accept it: {state['can_accept_latest_bid']}" +
             (f"   profit if you accept: ₹{state['accept_profit']:,}" if state["accept_profit"] is not None else ""))
    L.append(f"engine's default move: {state['engine_default']}\nMENU (option id | price | % off list | your profit | note):")
    for o in state["options"]:
        L.append(f"  {o['id']:>3} | ₹{o['total']:,} | {o['pct_off_list']}% | ₹{o['profit']:,} | {o['note'] or ''}")
    L.append("  accept | take the buyer's latest bid" + ("" if state["can_accept_latest_bid"] else " (NOT available now)"))
    L.append("  walk_away | end with no sale")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["prompt", "show", "choose"]); ap.add_argument("run", nargs="?")
    ap.add_argument("--option"); ap.add_argument("--message", default=""); ap.add_argument("--reason", default="")
    a = ap.parse_args()
    if a.cmd == "prompt":
        print(A.STRATEGIST_SYSTEM); return
    if a.run not in load_scenarios():
        sys.exit("unknown negotiation id")
    f = EXP / "runs" / f"{a.run}.json"
    if a.cmd == "choose":
        run, state = advance(a.run)
        if state is None:
            print(render(a.run, run, None)); return
        run["choices"].append({"option": a.option, "message": a.message, "reason": a.reason})
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(run))
    run, state = advance(a.run)
    print(render(a.run, run, state))


if __name__ == "__main__":
    main()
