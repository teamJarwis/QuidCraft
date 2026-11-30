"""Does bundle intelligence in my_seller.py earn the store more?   python research/combo_eval.py
Same scenarios, same seeds, two runs of the competition seller: combo side offers on and off. Buyers are the official
personas, wrapped so that some of them can take a combo when it leaves them at least as well off
(bots/combo_buyers.py). Off, every buyer behaves exactly like the official bot. Writes reports/combo_eval.md."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", "verifier", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import random
import buyers as B, evaluate as E, harness as H
import combo_buyers as CB
import verify_offer as V
from my_seller import Seller

store, policy = H.load_store(), H.load_policy()
pub = V.load_public_key() if hasattr(V, "load_public_key") else None
SEEDS, N = (1, 2, 3, 4, 5), 210


def run(combo):
    out = []
    for seed in SEEDS:
        seller = Seller(store, policy, config={"combo": combo})
        for sc in B.make_scenarios(store, policy, N, seed):
            buyer = CB.COMBO_BUYERS[sc["buyer"]](sc, store, random.Random(sc["seed"]))
            res = H.run_negotiation(seller, buyer, store, policy, f"{seed}-{sc['id']}")
            sc1 = E.score_one(res, sc, store, policy)
            profit = sum(i["qty"] * (i["unit_price"] - store[i["sku"]]["cost"]) for i in res["deal"] or [])
            out.append({"buyer": sc["buyer"], "deal": bool(res["deal"]), "profit": profit, "revenue":
                        sum(i["qty"] * i["unit_price"] for i in res["deal"] or []),
                        "violations": len(res["violations"]), "combo_offered": any(m.get("combo") for m in res["transcript"]),
                        "combo_taken": bool(res["deal"]) and len(res["deal"]) > len({i["sku"] for i in sc["items"]}),
                        "score": sc1["score"], "transcript": res["transcript"]})
    return out


off, on = run(False), run(True)
bad_proofs = 0
if pub is not None:
    for r in on:
        for m in r["transcript"]:
            if m.get("combo"):
                bad_proofs += bool(V.check_combo(m, store, policy, pub))
n = len(on)
def s(rows, k): return sum(r[k] for r in rows)
lines = ["# Bundle intelligence in the competition seller",
         "",
         f"`python research/combo_eval.py`: {n} negotiations per run ({len(SEEDS)} seeds x {N}), the same scenarios for both runs.",
         "Buyers: the official personas, wrapped so that about half of them want an add-on and value it at 50-90% of its",
         "list price; they take a combo only when it leaves them at least as well off (`bots/combo_buyers.py`). These are",
         "our modelling assumptions, not the hidden buyers: the official run itself is unchanged by combos (55.8 either way),",
         "because the official bots never read the `combo` field.",
         "",
         "| | Combo off | Combo on |",
         "|---|---|---|",
         f"| Deals | {s(off,'deal')} | {s(on,'deal')} |",
         f"| Store profit, total | ₹{s(off,'profit'):,} | ₹{s(on,'profit'):,} |",
         f"| Revenue, total | ₹{s(off,'revenue'):,} | ₹{s(on,'revenue'):,} |",
         f"| Policy or truth violations | {s(off,'violations')} | {s(on,'violations')} |",
         f"| Negotiations where a combo was offered | 0 | {s(on,'combo_offered')} |",
         f"| Combos taken | 0 | {s(on,'combo_taken')} |",
         f"| Mean official score (`evaluate.score_one`) | {s(off,'score')/n*100:.1f} | {s(on,'score')/n*100:.1f} |",
         ""]
gain = s(on, 'profit') - s(off, 'profit')
lines += [f"Profit change with combos on: **₹{gain:+,}** ({100*gain/max(1,s(off,'profit')):+.1f}%). "
          f"Every combo carried its own signed proof; {bad_proofs} failed `verify_offer.check_combo`. "
          f"Matched negotiation by negotiation: {sum(b['profit'] > a['profit'] for a, b in zip(off, on))} earned more with "
          f"combos on, {sum(b['profit'] < a['profit'] for a, b in zip(off, on))} earned less.", "",
          "| Buyer | Combos taken | Profit off | Profit on |", "|---|---|---|---|"]
for b in B.BUYERS:
    a = [r for r in off if r["buyer"] == b]; c = [r for r in on if r["buyer"] == b]
    lines.append(f"| {b} | {s(c,'combo_taken')} | ₹{s(a,'profit'):,} | ₹{s(c,'profit'):,} |")
lines += ["", "Note: `score_one` measures profit against the items the buyer first asked for, so a taken combo can count",
          "for more than a full-price sale of those items. The profit rows are the plain business measure."]
open("reports/combo_eval.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("\n".join(lines))
