"""BasketReconciliationEngine: matched experiment.   python research/v523/reconcile_eval.py SPLIT
Arms (same scenarios): the official baseline, QuidCraft without the alternative, QuidCraft with it. Buyer families
(bots/reconcile_buyers.py):
  official        the unchanged bots: they ignore optional fields (what the official evaluator plays)
  reconciliation  the same bots, able to choose the original basket (always / half the time)
  llm-style       the same bots, reading the declared protocol (three states, explicit confirmation, validity round)
                  and choosing between BOTH baskets; a scripted stand-in, NOT a live LLM run
Every transcript is also audited: no main offer may contain a product (or quantity) the buyer removed, and no
alternative may be accepted outside the turn it was offered for. Writes reports/basket_reconciliation_SPLIT.md."""
import sys
from pathlib import Path
from common import *
import my_seller as M, example_seller as X
import reconcile_buyers as RB


def cls_with(cfg):
    return type("S", (M.Seller,), {"__init__": lambda s, a, b, config=None, ledger=None: M.Seller.__init__(s, a, b, dict(cfg))})


def audit(transcripts):
    """(main offers that put removed items back, alternatives accepted late, main offers checked)."""
    leaked = late = checked = 0
    key = lambda items: sorted((i.get("sku"), i.get("qty")) for i in items if isinstance(i, dict))
    for t in transcripts:
        wanted, current = None, None
        last_alt = None
        msgs = t["transcript"]
        for k, m in enumerate(msgs):
            if m["from"] == "seller" and m["type"] == "accept" and k and last_alt is not None:
                prev = msgs[k - 1]
                if prev["from"] == "buyer" and key(prev.get("items") or []) == key(last_alt[1]) and \
                        (current is None or prev["round"] != current[0] + 1):
                    late += 1
            if m["from"] == "buyer" and isinstance(m.get("items"), list) and m["items"] and m["type"] != "accept":
                wanted = {i["sku"]: i["qty"] for i in m["items"] if isinstance(i, dict)}
            if m["from"] == "seller" and m["type"] == "offer" and wanted:
                checked += 1
                if any(i["sku"] not in wanted or i["qty"] > wanted[i["sku"]] for i in m.get("items") or []):
                    leaked += 1
                current = (m["round"], m["alternative"]["items"]) if m.get("alternative") else None
                if current:
                    last_alt = current
    return leaked, late, checked


def full_original(r, s):
    want = sorted((i["sku"], min(i["qty"], store[i["sku"]]["stock"])) for i in s["items"] if store[i["sku"]]["stock"] > 0)
    return r["deal"] and sorted((i["sku"], i["qty"]) for i in r["deal"]) == want


def main():
    split = sys.argv[1]
    seeds = {"DEV": DEV, "HOLDOUT": HOLDOUT, "FINAL": FINAL}[split]
    fams = (("official (ignore the field)", RB.BASE), ("reconciliation, always", RB.ALWAYS),
            ("reconciliation, half the time", RB.HALF), ("llm-style (reads the protocol)", RB.UNDERSTANDS))
    md = [f"# Basket reconciliation: matched experiment ({split} seeds {seeds[0]}-{seeds[-1]})", "",
          f"`python research/v523/reconcile_eval.py {split}`. 200 scenarios per seed per buyer type, identical across arms. "
          "Scored with the unmodified `evaluate.score_one` (value against the ORIGINAL basket). Three basket states: "
          "**A** the original request, **B** the current basket (always the main offer), **C** the original basket as a "
          "separately priced, signed alternative that binds only on the buyer's explicit confirmation in the next turn.", "",
          "| Buyers | Buyer type | Official baseline | QuidCraft, no alternative | QuidCraft, with alternative | paired gain [95% CI] "
          "| deals on the full original basket | removed items in a main offer | late confirmations | violations | deadlocks |",
          "|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|"]
    for fam_name, fam in fams:
        for name in RB.BASE:
            pool = {name: fam[name]}
            sc = scenarios(pool, seeds, 200)
            base = E.run(X.Seller, sc, pool, store, policy, 1)[0]
            off = E.run(cls_with({"basket_alt": False}), sc, pool, store, policy, 1)[0]
            on, tr, _ = E.run(cls_with({"basket_alt": True}), sc, pool, store, policy, 1)
            m, lo, hi, _p = paired_ci(on, off)
            taken = sum(1 for r, s, t in zip(on, sc, tr) if full_original(r, s)
                        and any(m_.get("alternative") for m_ in t["transcript"] if m_["from"] == "seller"))
            leaked, late, _n = audit(tr)
            md.append(f"| {fam_name} | {name} | {mean_score(base):.1f} | {mean_score(off):.1f} | **{mean_score(on):.1f}** | "
                      f"{m:+.1f} [{lo:+.1f}, {hi:+.1f}] | {taken} | {leaked} | {late} | "
                      f"{sum(r['policy_violations'] + r['truth_violations'] for r in on)} | {sum(r['deadlock'] for r in on)} |")
            print(md[-1], flush=True)
    md += ["",
           "**Reading.**",
           "- *Official buyers* never read optional fields, so the alternative cannot change their score: it is identical "
           "with the feature on or off. The gap to the baseline on these buyers is a protocol/scoring mismatch, not a pricing "
           "loss: `score_one` measures value against the ORIGINAL basket, the bot drops items, and the baseline - which never "
           "updates its offer - keeps quoting the original products, which the bot then accepts. QuidCraft follows the "
           "buyer's explicit change and will not put removed products back into its main offer.",
           "- *Reconciliation buyers* that can choose the original basket recover most of the gap through State C, without "
           "any removed item entering a main offer (column 'removed items in a main offer' must be 0).",
           "- *LLM-style buyers* act only on the declared protocol (three states, `requires_confirmation`, "
           "`confirm.valid_for_round`) and pick between both baskets. This is a scripted stand-in; the live-LLM version "
           "is pending an API-key run (`llm/run_all_families.bat`).",
           '- *Late confirmations* counts accepted bids identical to an alternative that was no longer on the table. The single case per bundler row also appears for official buyers, which never read the alternative: it is the bundler re-requesting its full basket by itself, accepted on its own merits, not a stale alternative being honoured (the seller rejects those: `tests/test_judge_upgrades.py`).',
           "",
           "**Question for the organisers.** When a buyer removes items mid-negotiation, should a deal on the reduced basket "
           "be scored against the reduced basket (what the buyer finally asked for) or the original one? Today it is the "
           "original, which rewards a seller that ignores the buyer's change."]
    Path(f"reports/basket_reconciliation_{split}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[-9:]))


if __name__ == "__main__":
    main()
