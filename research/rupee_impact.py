"""Store profit in rupees, QuidCraft vs the official baseline.   python research/rupee_impact.py -> reports/rupee_impact.md/.json

Plays exactly what evaluate.py plays (official buyers, 210 scenarios per seed, one Seller instance per run, the
referee's own run_negotiation) and adds up, for every closed deal, (agreed unit price - cost from store.csv) x quantity.
Deals the referee voids count as no sale. Seeds: 0 (the official run) and 0-19."""
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import buyers as B
import evaluate as E
import harness as H
import example_seller as X
import my_seller as M

STORE, POLICY = H.load_store(), H.load_policy()


def lines(deal):
    return deal["items"] if isinstance(deal, dict) else deal


def profit_of(deal):
    return sum((int(l["unit_price"]) - STORE[l["sku"]]["cost"]) * int(l["qty"]) for l in lines(deal)) if deal else 0


def play(cls, seed):
    seller, out = cls(STORE, POLICY), []
    for sc in B.make_scenarios(STORE, POLICY, 210, seed, B.BUYERS):
        res = H.run_negotiation(seller, B.BUYERS[sc["buyer"]](sc, STORE, random.Random(sc["seed"])), STORE, POLICY, sc["id"])
        row = E.score_one(res, sc, STORE, POLICY)
        out.append({"profit": profit_of(res["deal"]) if res["ended"] == "deal" else 0, "deal": res["ended"] == "deal",
                    "deadlock": row["deadlock"], "buyer": sc["buyer"],
                    "list_profit": sum((STORE[l["sku"]]["price"] - STORE[l["sku"]]["cost"]) * int(l["qty"])
                                       for l in lines(res["deal"])) if res["ended"] == "deal" else 0})
    return out


def summary(rows):
    n = len(rows)
    return {"negotiations": n, "deals": sum(r["deal"] for r in rows), "deadlocks": sum(r["deadlock"] for r in rows),
            "profit": sum(r["profit"] for r in rows), "profit_per_1000": round(1000 * sum(r["profit"] for r in rows) / n),
            "profit_per_deal": round(sum(r["profit"] for r in rows) / max(1, sum(r["deal"] for r in rows)))}


def main():
    res = {}
    for label, seeds in (("official_seed0", [0]), ("seeds_0_19", range(20))):
        res[label] = {}
        for k, cls in (("quidcraft", M.Seller), ("baseline", X.Seller)):
            rows = [r for s in seeds for r in play(cls, s)]
            res[label][k] = summary(rows)
        q, b = res[label]["quidcraft"], res[label]["baseline"]
        res[label]["extra_profit_per_1000"] = q["profit_per_1000"] - b["profit_per_1000"]
        res[label]["extra_profit_pct"] = round(100 * (q["profit"] - b["profit"]) / b["profit"], 1)
    (ROOT / "reports" / "rupee_impact.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    md = ["# Store profit in rupees", "", "`python research/rupee_impact.py`. Official buyers, exactly as `evaluate.py` plays "
          "them; profit = (agreed price - cost in `store.csv`) x quantity, summed over closed deals.", "",
          "| Run | Seller | Negotiations | Deals | Deadlocks | Store profit | Per 1,000 negotiations | Per deal |",
          "|---|---|---:|---:|---:|---:|---:|---:|"]
    for label, name in (("official_seed0", "Official run (seed 0)"), ("seeds_0_19", "Seeds 0-19")):
        for k, who in (("baseline", "Official baseline"), ("quidcraft", "QuidCraft")):
            s = res[label][k]
            md.append(f"| {name} | {who} | {s['negotiations']:,} | {s['deals']:,} | {s['deadlocks']} | ₹{s['profit']:,} | "
                      f"₹{s['profit_per_1000']:,} | ₹{s['profit_per_deal']:,} |")
        md.append(f"| | **Difference** | | | | **{res[label]['extra_profit_pct']:+.1f}%** | "
                  f"**{'+' if res[label]['extra_profit_per_1000'] >= 0 else '-'}₹{abs(res[label]['extra_profit_per_1000']):,}** | |")
    md += ["", "Limits: these are the kit's simulated buyers and the kit's catalogue, not a real store's shoppers."]
    (ROOT / "reports" / "rupee_impact.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
