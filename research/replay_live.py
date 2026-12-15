"""Replay a recorded live LLM-buyer run against the CURRENT seller.

    python research/replay_live.py [reports/live/transcripts.jsonl]  -> reports/live/replay.md

Each recorded buyer's own messages are fed, in order, to the current my_seller.py until it accepts or walks, or the
buyer walked. This is an estimate: a live buyer might have answered the new seller's offers differently. Values use
the evaluator's formula (profit on the deal / profit if the sellable basket sold at list price)."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import json, sys
import harness as H
import my_seller as M

ST, PO = H.load_store(), H.load_policy()


def value(deal, first_request):
    pot = sum(min(i["qty"], ST[i["sku"]]["stock"]) * (ST[i["sku"]]["price"] - ST[i["sku"]]["cost"]) for i in first_request)
    if not deal or pot <= 0:
        return 0.0
    return sum(i["qty"] * (i["unit_price"] - ST[i["sku"]]["cost"]) for i in deal) / pot


def replay(transcript, nid):
    seller = M.Seller(ST, PO, {"profile": "competition"})
    seller.start(nid)
    last_offer = None
    for m in [x for x in transcript if x["from"] == "buyer"]:
        msg = {k: v for k, v in m.items() if k != "from"}
        if msg["type"] == "accept" and last_offer:   # as the harness does: the buyer takes our last offer
            return last_offer, f"buyer takes our offer ₹{sum(i['qty'] * i['unit_price'] for i in last_offer):,} (round {msg['round']})"
        if msg["type"] in ("walk_away", "accept"):
            return None, f"buyer {msg['type'].replace('_', ' ')} (round {msg['round']})"
        resp = seller.respond(json.loads(json.dumps(msg)))
        if resp["type"] == "offer":
            last_offer = resp.get("items")
        if resp["type"] == "accept":
            return msg["items"], f"accepts ₹{sum(i['qty'] * i['unit_price'] for i in msg['items']):,} (round {msg['round']})"
        if resp["type"] == "walk_away":
            return None, f"walks away (round {msg['round']})"
    return None, "no decision"


def outcome(res):
    if res["deal"]:
        return f"deal ₹{sum(i['qty'] * i['unit_price'] for i in res['deal']):,} (round {res['rounds']})"
    return f"{res['ended'].replace('_', ' ')} (round {res['rounds']})"


def main(path):
    recs = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    sellers = sorted({r["seller"] for r in recs})
    old = [r for r in recs if not r["seller"].startswith("baseline")]
    base = {r["result"]["id"]: r for r in recs if r["seller"].startswith("baseline")}
    rows, s_old, s_new, s_base, n = [], 0.0, 0.0, 0.0, 0
    for r in old:
        t, nid = r["transcript"]["transcript"], r["result"]["id"]
        req = t[0]["items"]
        deal, what = replay(t, nid)
        vo, vn = value(r["result"]["deal"], req), value(deal, req)
        vb = value(base[nid]["result"]["deal"], req) if nid in base else 0.0
        s_old, s_new, s_base, n = s_old + vo, s_new + vn, s_base + vb, n + 1
        rows.append(f"| {nid} | {r['result']['buyer']} | {outcome(r['result'])} | {what} | "
                    f"{outcome(base[nid]['result']) if nid in base else 'n/a'} |")
    md = ["# Replay of a live LLM-buyer run against the current seller", "",
          f"Source: `{path}` ({n} negotiations per seller; sellers in the recording: {', '.join(sellers)}). "
          "Each recorded buyer's own messages are fed to the current `my_seller.py`. This is an estimate: a live buyer "
          "might have answered different offers differently.", "",
          "| | Mean score (evaluator's value formula) |", "|---|---|",
          f"| Seller as recorded | {100 * s_old / n:.1f} |", f"| **Current seller, replayed** | **{100 * s_new / n:.1f}** |",
          f"| Baseline as recorded | {100 * s_base / n:.1f} |", "",
          "| Negotiation | Buyer | Recorded seller | Current seller (replayed) | Baseline (recorded) |", "|---|---|---|---|---|", *rows, ""]
    out = _Path(path).with_name("replay.md")
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[4:8]))
    print(f"wrote {out}")
    return 100 * s_new / n, 100 * s_base / n


if __name__ == "__main__":
    import live_runs
    main(sys.argv[1] if len(sys.argv) > 1 else str(_ROOT / "reports" / "live" / "transcripts.jsonl"))
