"""Replay a recorded negotiation turn by turn, with the seller's audit trail (what the engine decided, what the LLM advisor
proposed, what was kept and why).

    python replay.py reports/live/transcripts.jsonl            # list negotiations
    python replay.py reports/live/transcripts.jsonl <id>       # replay one (substring match; add --seller baseline to pick a run)
"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import json, sys

def main():
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    if not args: sys.exit(__doc__)
    rows = [json.loads(l) for l in open(args[0], encoding="utf-8") if l.strip()]
    want = args[1] if len(args) > 1 else None
    pick = None
    if "--seller" in sys.argv: pick = sys.argv[sys.argv.index("--seller") + 1]
    if not want:
        for r in rows:
            res = r["result"]; print(f"{r.get('seller', '-'):20} {res['id']:28} {res['buyer']:18} ended={res['ended']:14} rounds={res['rounds']}")
        return
    for r in rows:
        if want in r["result"]["id"] and (not pick or pick in r.get("seller", "")):
            res = r["result"]; print(f"== {res['id']}  buyer={res['buyer']}  seller={r.get('seller', '-')}  ended={res['ended']}")
            audit = {a["round"]: a for a in (r.get("audit") or [])}
            for m in r["transcript"]["transcript"] if isinstance(r["transcript"], dict) else r["transcript"]:
                who = m.get("from", "?"); items = m.get("items")
                tot = sum(i["qty"] * i["unit_price"] for i in items) if items and all("unit_price" in i for i in items) else None
                print(f"[r{m.get('round', '?')}] {who:7} {m.get('type', ''):9} {('Rs ' + format(tot, ',')) if tot else '':>10}  {str(m.get('text', ''))[:140]}")
                a = audit.get(m.get("round"))
                if who == "seller" and a:
                    print(f"        engine: {a['engine']['type']} {a['engine']['total'] or ''} | llm: {a['llm'] and (a['llm'].get('intent'), a['llm'].get('strategy'))} | kept: {a['final']['type']} {a['final']['total'] or ''} | {', '.join(a['overrides']) or 'no overrides'}")
            return
    sys.exit("no negotiation matches " + want)

if __name__ == "__main__": main()
