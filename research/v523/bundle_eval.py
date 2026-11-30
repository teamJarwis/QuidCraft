"""Matched bundle experiment.     python research/v523/bundle_eval.py SPLIT [min_ev ...]

Same scenarios (SPLIT seeds x 210, official personas) for every arm:
  OFF   no combos at all
  A     ComboPlanner, the v5.22 rule (default before this release)
  B     AdaptiveBundleOptimizer (expected value), at each min_ev given (rupees of expected incremental profit)
Buyer families: COMBO_BUYERS (the family the model was fitted on, other seeds) and COMBO_BUYERS_ALT (never fitted).
Also replays the plain official buyers to show the primary negotiation is untouched. Writes reports/bundle_eval_SPLIT.md."""
import random, statistics, sys
from pathlib import Path
from common import *
import combo_buyers as CB
import my_seller as M
sys.path.insert(0, str(ROOT / "verifier"))
import verify_offer as V


def arm(cfg, family, seeds):
    rows = []
    for seed in seeds:
        seller = M.Seller(store, policy, config=cfg)
        for sc in B.make_scenarios(store, policy, 210, seed):
            buyer = family[sc["buyer"]](sc, store, random.Random(sc["seed"]))
            res = H.run_negotiation(seller, buyer, store, policy, f"{seed}-{sc['id']}")
            s1 = E.score_one(res, sc, store, policy)
            deal = res["deal"] or []
            offered = [m for m in res["transcript"] if m["from"] == "seller" and m.get("combo")]
            taken = bool(deal) and len({i["sku"] for i in deal}) > len({i["sku"] for i in sc["items"]})
            bad_proofs = sum(bool(V.check_combo(m, store, policy, V.load_public_key())) for m in offered if m["combo"].get("proof"))
            rows.append({"id": f"{seed}-{sc['id']}", "buyer": sc["buyer"], "deal": bool(deal),
                         "revenue": sum(i["qty"] * i["unit_price"] for i in deal),
                         "profit": sum(i["qty"] * (i["unit_price"] - store[i["sku"]]["cost"]) for i in deal),
                         "offers": len(offered), "offered": bool(offered), "taken": taken, "score": s1["score"],
                         "margin_kept": s1["margin_kept"], "viol": len(res["violations"]), "bad_proofs": bad_proofs,
                         "deadlock": res["ended"] == "deadlock"})
    return rows


def ci_profit(a, b, n=4000, seed=3):
    d = [x["profit"] - y["profit"] for x, y in zip(a, b)]
    rng = random.Random(seed)
    boots = sorted(statistics.mean(rng.choices(d, k=len(d))) for _ in range(n))
    return statistics.mean(d), boots[int(.025 * n)], boots[int(.975 * n) - 1], sum(d)


def table(arms, off):
    out = ["| arm | combo offers sent | negotiations with a combo | combos taken | take rate (per negotiation offered) | deals | "
           "deal rate | margin kept | revenue | profit | extra profit vs no combos [95% CI per negotiation] | violations | bad proofs | deadlocks |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, rows in arms.items():
        n_off = sum(r["offered"] for r in rows)
        deals = [r for r in rows if r["deal"]]
        m, lo, hi, tot = ci_profit(rows, off)
        out.append(f"| {name} | {sum(r['offers'] for r in rows):,} | {n_off:,} | {sum(r['taken'] for r in rows)} | "
                   f"{(sum(r['taken'] for r in rows) / n_off if n_off else 0):.1%} | {len(deals):,} | {len(deals) / len(rows):.3f} | "
                   f"{statistics.mean(r['margin_kept'] for r in deals):.3f} | ₹{sum(r['revenue'] for r in rows):,} | "
                   f"₹{sum(r['profit'] for r in rows):,} | ₹{tot:+,} (₹{m:+.1f} [{lo:+.1f}, {hi:+.1f}]) | "
                   f"{sum(r['viol'] for r in rows)} | {sum(r['bad_proofs'] for r in rows)} | {sum(r['deadlock'] for r in rows)} |")
    return out


def main():
    split = sys.argv[1]
    seeds = {"DEV": DEV, "HOLDOUT": HOLDOUT, "FINAL": FINAL}[split]
    levels = [float(x) for x in sys.argv[2:]] or [0.0]
    md = [f"# Bundle intelligence: matched experiment ({split} seeds {seeds[0]}-{seeds[-1]})", "",
          f"`python research/v523/bundle_eval.py {split} {' '.join(sys.argv[2:])}`. {len(seeds) * 210:,} negotiations per arm, "
          "identical scenarios and buyer seeds in every arm. `A` = ComboPlanner (the previous rule); `B` = "
          "AdaptiveBundleOptimizer at the given minimum expected incremental profit (₹). Every combo is an optional side "
          "offer in its own `combo` field; the plain offer's items and price are never changed by it.", ""]
    for fam_name, fam in (("COMBO_BUYERS (fitted family, unseen seeds)", CB.COMBO_BUYERS),
                          ("COMBO_BUYERS_ALT (different buyer specification, never fitted)", CB.COMBO_BUYERS_ALT)):
        off = arm({"combo": False}, fam, seeds)
        arms = {"OFF (no combos)": off, "A ComboPlanner": arm({"combo": True, "bundle_opt": False}, fam, seeds)}
        for lv in levels:
            arms[f"B optimizer, min_ev ₹{lv:g}"] = arm({"combo": True, "bundle_opt": True, "bundle_min_ev": lv}, fam, seeds)
        md += [f"## {fam_name}", ""] + table(arms, off) + [""]
        a, b = arms["A ComboPlanner"], arms[f"B optimizer, min_ev ₹{levels[0]:g}"]
        m, lo, hi, tot = ci_profit(b, a)
        md += [f"B (min_ev ₹{levels[0]:g}) minus A, paired per negotiation: ₹{m:+.2f} [{lo:+.2f}, {hi:+.2f}] per negotiation, "
               f"₹{tot:+,} in total. Deal rate {statistics.mean(r['deal'] for r in b):.3f} vs {statistics.mean(r['deal'] for r in a):.3f}.", ""]
    plain = {"A": arm({"combo": True, "bundle_opt": False}, B.BUYERS, seeds),
             "B": arm({"combo": True, "bundle_opt": True}, B.BUYERS, seeds)}
    same = sum(x["profit"] == y["profit"] and x["deal"] == y["deal"] for x, y in zip(plain["A"], plain["B"]))
    md += ["## Primary negotiation untouched", "",
           f"Official personas that never read the `combo` field: {same:,} of {len(plain['A']):,} negotiations end with the "
           "identical deal and profit under A and B (the optimizer only changes the side offer).", ""]
    Path(f"reports/bundle_eval_{split}.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
