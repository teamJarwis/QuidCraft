"""Analyse a real-shopper study run on the desk (protocol: docs/shopper_study.md).

    python research/shopper_study.py [--tx data/transactions.json] [--survey survey.csv] [--out reports/shopper_study.md]

Reads the desk's own record of every live negotiation (data/transactions.json, written by app/server.py) and the
anonymous post-chat survey (CSV: participant,task,fair,clear,misled,use_again; fair/clear on 1-5, misled and use_again
yes/no). Checks the success criteria and stop rules fixed in the protocol BEFORE the study, and reports them as
pass/fail. With no live data it says so and writes nothing that looks like a result."""
import argparse
import csv
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CRITERIA = [
    ("Policy and truthfulness violations", lambda m: m["violations"] == 0, "0"),
    ("Participants who say they were misled", lambda m: m["misled"] == 0, "0"),
    ("Mean fairness rating (1-5)", lambda m: m["fair"] is not None and m["fair"] >= 3.5, "at least 3.5"),
    ("Mean clarity rating (1-5)", lambda m: m["clear"] is not None and m["clear"] >= 3.5, "at least 3.5"),
    ("Negotiations that end in a deal", lambda m: m["deal_rate"] >= 0.5, "at least 50%"),
]


def load_survey(path):
    if not path:
        return []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def metrics(tx, survey):
    live = [t for t in tx if t.get("buyer") == "live desk"]
    deals = [t for t in live if t.get("status") == "closed" and t.get("lines")]
    num = lambda rows, k: [float(r[k]) for r in rows if str(r.get(k, "")).strip()]
    yes = lambda rows, k: sum(str(r.get(k, "")).strip().lower() in ("yes", "y", "1", "true") for r in rows)
    fair, clear = num(survey, "fair"), num(survey, "clear")
    return {"negotiations": len(live), "deals": len(deals), "deal_rate": len(deals) / len(live) if live else 0.0,
            "violations": sum(t.get("policy_violations", 0) + t.get("truth_violations", 0) for t in live),
            "mean_rounds": statistics.mean(t["rounds"] for t in live) if live else None,
            "mean_discount": statistics.mean(t["discount"] for t in deals) if deals else None,
            "mean_margin": statistics.mean(t["margin"] for t in deals) if deals else None,
            "responses": len(survey), "fair": statistics.mean(fair) if fair else None,
            "clear": statistics.mean(clear) if clear else None, "misled": yes(survey, "misled"),
            "use_again": yes(survey, "use_again")}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--tx", default=str(ROOT / "data" / "transactions.json"))
    ap.add_argument("--survey")
    ap.add_argument("--out", default=str(ROOT / "reports" / "shopper_study.md"))
    a = ap.parse_args(argv)
    tx = json.loads(Path(a.tx).read_text(encoding="utf-8")) if Path(a.tx).exists() else []
    m = metrics(tx, load_survey(a.survey))
    if not m["negotiations"]:
        print("No live-desk negotiations found: the shopper study has not been run. Nothing written.")
        return 1
    fmt = lambda v, p=False: "n/a" if v is None else (f"{v:.0%}" if p else f"{v:.2f}")
    md = ["# Real-shopper study: results", "",
          f"`python research/shopper_study.py`. Protocol, consent and the criteria below: `docs/shopper_study.md`. "
          f"{m['negotiations']} live negotiations, {m['responses']} survey responses.", "",
          "| Measure | Value |", "|---|---|",
          f"| Deals | {m['deals']} of {m['negotiations']} ({fmt(m['deal_rate'], True)}) |",
          f"| Mean rounds | {fmt(m['mean_rounds'])} |",
          f"| Mean discount from list on deals | {fmt(m['mean_discount'], True)} |",
          f"| Mean margin on deals | {fmt(m['mean_margin'], True)} |",
          f"| Fairness / clarity (1-5) | {fmt(m['fair'])} / {fmt(m['clear'])} |",
          f"| Said they were misled | {m['misled']} |",
          f"| Would use it again | {m['use_again']} of {m['responses']} |", "",
          "## Criteria fixed before the study", "", "| Criterion | Target | Result |", "|---|---|---|"]
    for name, ok, target in CRITERIA:
        md.append(f"| {name} | {target} | {'PASS' if ok(m) else 'FAIL'} |")
    Path(a.out).write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
