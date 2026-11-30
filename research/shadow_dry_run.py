"""A dry run of docs/pilot.md's week-1 "Shadow" mode: for each recorded negotiation, pull every signed offer
the seller would have shown a real buyer, verify its proof with the standard-library-only checker (no trust in
the seller that produced it), and write a sampled review log in the exact shape week 1 asks the store owner to
read (50 logs, signed proof, pass/fail).

This is NOT a real pilot: the buyer traffic is recorded live-LLM transcripts (reports/live_groq_run*), not a
real store's real buyer-agent traffic, and nothing here is live or in shadow against a real storefront. What it
does demonstrate, for real: the shadow-mode machinery itself -- logging every would-have-offered price with its
signed proof, and an owner (or this script, standing in for one) being able to verify each one independently --
actually works end to end, against the most realistic buyer behaviour available in this repo (live model-driven
buyers, not purely scripted bots). Run: python3 research/shadow_dry_run.py
"""
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for d in ("verifier", ""):
    if str(ROOT / d) not in sys.path:
        sys.path.insert(0, str(ROOT / d))
import verify_offer as V
import harness as H

STORE, POLICY = H.load_store(), H.load_policy()
PUB = V.load_public_key()


def load_recorded(seller_prefix="engine"):
    out = []
    sys.path.insert(0, str(ROOT / "research"))
    import live_runs
    for path in [d / "transcripts.jsonl" for d in live_runs.run_dirs() if d.name.startswith("live_groq_run")]:
        for line in open(path, encoding="utf-8"):
            rec = json.loads(line)
            if rec["seller"].startswith(seller_prefix):
                out.append(rec)
    return out


def main():
    recs = load_recorded()
    rows = []
    total_offers = total_verified = 0
    for rec in recs:
        t = rec["transcript"]["transcript"]
        n, fails = V.check_transcript(t, STORE, POLICY, PUB, audit=True)
        offers = [m for m in t if m["from"] == "seller" and m["type"] in ("offer", "deal", "counter")]
        total_offers += n
        total_verified += n - len(fails)
        rows.append({
            "id": rec["result"]["id"], "buyer": rec["result"]["buyer"], "rounds": rec["result"]["rounds"],
            "ended": rec["result"]["ended"], "deal": rec["result"]["deal"],
            "offers_checked": n, "proof_failures": fails,
            "first_offer": next((totals_text(m, STORE) for m in offers), None),
            "last_offer": next((totals_text(m, STORE) for m in reversed(offers)), None),
        })

    random.seed(0)
    sample = rows if len(rows) <= 50 else random.sample(rows, 50)
    sample.sort(key=lambda r: r["id"])

    md = ["# Shadow-mode dry run (NOT a real pilot)", "",
          "Stands in for docs/pilot.md's week 1: every negotiation here comes from recorded live-LLM-buyer "
          "transcripts (`reports/live_groq_run*`), not a real store's real traffic. What's genuine is the "
          f"mechanics -- {len(recs)} recorded negotiations, {total_offers} signed seller offers independently "
          f"re-verified (not trusted) with `verifier/verify_offer.py`, {total_offers - total_verified} failures.",
          "", "A real pilot's week 1 still needs a real store and real buyer-agent traffic; this only shows the "
          "logging-and-verification loop it depends on already works.", "",
          f"## Sampled review log ({len(sample)} of {len(rows)})", "",
          "| id | buyer | rounds | ended | deal | offers checked | proof failures | first offer | last offer |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in sample:
        md.append(f"| {r['id']} | {r['buyer']} | {r['rounds']} | {r['ended']} | "
                   f"{'yes' if r['deal'] else 'no'} | {r['offers_checked']} | {len(r['proof_failures']) or 0} | "
                   f"{r['first_offer'] or '-'} | {r['last_offer'] or '-'} |")
    out = ROOT / "reports" / "shadow_dry_run.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"{len(recs)} negotiations, {total_offers} offers checked, {total_offers - total_verified} failures -> {out}")


def totals_text(m, store):
    t = sum(it["qty"] * it["unit_price"] for it in m.get("items", []))
    return f"Rs{t:,.0f}"


if __name__ == "__main__":
    main()
