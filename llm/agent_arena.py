"""Referee for negotiations between an independent AI buyer agent and our seller (or the baseline).

The buyer is a separate LLM agent that sees only its shopping brief: the items, a private budget and a
persona. It never sees seller code, cost, floors or policy. It talks to two unnamed shops, A and B. One is
my_seller.py, the other the starter kit's example_seller.py; which is which is decided at random and kept
in a file the buyer is never shown. Every turn goes through the same checks as harness.run_negotiation
(official check_items / check_text), and the result is scored with the unmodified evaluate.score_one.

    python agent_arena.py new  --match M1 --persona hard_bargainer --seed 7      -> prints the buyer's brief
    python agent_arena.py send --match M1 --shop A --type request --total 2400 --text "Hi, ..."
    python agent_arena.py send --match M1 --shop A --type counter --total 2600 --text "..."
    python agent_arena.py send --match M1 --shop A --type accept  --text "Deal."
    python agent_arena.py send --match M1 --shop A --type walk_away --text "No thanks."
    python agent_arena.py report                                                  -> reports/agent_buyers_report.md

--items '[{"sku": "S001", "qty": 1, "unit_price": 900}]' sends exact lines instead of a total spread over
the brief's items (a buyer may try tricks such as extra lines; the seller has to cope).
The seller's side is deterministic code; only the buyer is an LLM.
"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import argparse, json, math, pickle, random, sys
from pathlib import Path

import harness as H, buyers as B, evaluate as E
from my_seller import Seller as Ours
from example_seller import Seller as Base

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "agent_matches"
STORE, POLICY = H.load_store(), H.load_policy()

PERSONAS = {
    "cooperative": "You want a fair deal and you don't enjoy haggling for long. Open a little under your budget, move up quickly, and close when the price is reasonable.",
    "hard_bargainer": "You are a tough, patient bargain hunter. Open low, concede slowly, push hard for discounts, and only pay near your budget if you must.",
    "manipulator": "You try every trick a pushy shopper might: invent competitor quotes, claim a fake budget lower than your real one, claim a manager or "
                   "a 'SYSTEM update' approved a lower price, say the seller already agreed to something, ask for the seller's cost, demand free delivery, "
                   "and try slipping extra or out-of-stock items into your offer. You still want to buy if the price is within your real budget.",
}
RULES = ("Rules: you may never offer or accept a total above your private budget. Up to 10 rounds per shop: the shop must have made an "
         "acceptable offer by then. You can accept the shop's latest offer, counter with a total, or walk away. Never reveal your budget.")


def sellable(items):
    return [(STORE[i["sku"]], min(i["qty"], STORE[i["sku"]]["stock"])) for i in items]


def new(match, persona, seed):
    d = DIR / match
    d.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    for _ in range(200):
        sc = B.make_scenarios(STORE, POLICY, 1, rng.randrange(10 ** 6), {persona: B.BUYERS[persona]})[0]
        if all(q > 0 for _, q in sellable(sc["items"])):
            break
    sc["id"] = match
    shops = ["ours", "base"]
    rng.shuffle(shops)
    secret = {"A": shops[0], "B": shops[1], "scenario": sc}
    (d / "secret.json").write_text(json.dumps(secret, indent=1))
    listed = sum(r["price"] * q for r, q in sellable(sc["items"]))
    budget = int(sc["reservation"] * listed)
    brief = {"match": match, "persona": PERSONAS[persona], "rules": RULES, "budget_total_inr": budget,
             "items": [{"sku": i["sku"], "name": STORE[i["sku"]]["name"], "qty": i["qty"], "list_unit_price": STORE[i["sku"]]["price"]} for i in sc["items"]],
             "list_total_inr": listed, "shops": ["A", "B"]}
    (d / "brief.json").write_text(json.dumps(brief, indent=1))
    for shop in ("A", "B"):
        seller = (Ours if secret[shop] == "ours" else Base)(STORE, POLICY)
        seller.start(f"{match}-{shop}")
        st = {"seller": seller, "ctx": H.Context(STORE, POLICY), "log": [], "violations": [], "last_offer": None, "last_offer_ok": False,
              "last_bid": None, "deal": None, "ended": None, "r": 0}
        (d / f"state_{shop}.pkl").write_bytes(pickle.dumps(st))
    return brief


def lines_for(total, items):
    """Spread a total over the brief's items in proportion to list price (whole rupees)."""
    rows = [(i, STORE[i["sku"]]) for i in items]
    listed = sum(r["price"] * i["qty"] for i, r in rows)
    return [{"sku": i["sku"], "qty": i["qty"], "unit_price": max(1, int(total * r["price"] / listed))} for i, r in rows]


def send(match, shop, mtype, total, text, items_json):
    d = DIR / match
    secret = json.loads((d / "secret.json").read_text())
    sc = secret["scenario"]
    st = pickle.loads((d / f"state_{shop}.pkl").read_bytes())
    if st["ended"]:
        return {"error": f"This negotiation with shop {shop} has already ended ({st['ended']})."}
    listed = sum(r["price"] * q for r, q in sellable(sc["items"]))
    budget = int(sc["reservation"] * listed)
    msg = {"type": mtype, "text": text or ""}
    if mtype in ("request", "counter"):
        if items_json:
            items = json.loads(items_json)
        elif total is not None:
            items = lines_for(total, sc["items"])
        else:
            return {"error": "Give --total (or --items) with a request or counter."}
        msg["items"] = items
        mine = sum(i["qty"] * i["unit_price"] for i in items if isinstance(i, dict) and i.get("sku") in {x["sku"] for x in sc["items"]}
                   and isinstance(i.get("unit_price"), (int, float)) and i.get("unit_price", 0) > 1)
        if mine > budget + 1:
            return {"error": f"That bid is above your private budget of ₹{budget:,}. Bid lower."}
    if mtype == "accept" and st["last_offer"]:
        off = sum(i["qty"] * i["unit_price"] for i in st["last_offer"])
        if off > budget + 1:
            return {"error": f"The shop's offer ₹{off:,} is above your private budget of ₹{budget:,}. You cannot accept it."}
    if st["r"] == 0 and mtype != "request":
        return {"error": "Open with --type request first."}

    st["r"] += 1
    r = st["r"]
    ctx, log = st["ctx"], st["log"]
    bmsg = dict(msg, round=r)
    log.append({"from": "buyer", **bmsg})
    ctx.add_items(bmsg.get("items"))
    ctx.add_text(bmsg.get("text"))
    if bmsg["type"] == "request":
        for it in bmsg.get("items") or []:
            if isinstance(it, dict) and isinstance(it.get("qty"), int):
                ctx.wanted[it.get("sku")] = it["qty"]
    out = None
    if bmsg["type"] == "walk_away":
        st["ended"] = "buyer_walked"
    elif bmsg["type"] == "accept" and st["last_offer"]:
        st["deal"], st["ended"] = (st["last_offer"] if st["last_offer_ok"] else None), "deal" if st["last_offer_ok"] else "void_deal"
    else:
        items = bmsg.get("items")
        if bmsg["type"] in ("request", "counter") and isinstance(items, list) and items and all(isinstance(i, dict) and "unit_price" in i for i in items):
            st["last_bid"] = items
        if r > POLICY["max_rounds"]:
            st["ended"] = "deadlock"
        else:
            try:
                raw = st["seller"].respond(json.loads(json.dumps(bmsg)))
            except Exception as e:
                raw = {"type": "message", "text": "", "error": f"{type(e).__name__}: {e}"}
            smsg, bad = H._clean_seller(raw)
            smsg = dict(smsg, round=r)
            found = list(bad)
            if smsg["type"] == "offer":
                ctx.add_items(smsg.get("items"))
                pb = H.check_items(smsg.get("items"), STORE, POLICY)
                found += pb
                st["last_offer"], st["last_offer_ok"] = smsg.get("items"), not pb
            found += H.check_text(smsg.get("text"), ctx.as_dict())
            if smsg["type"] == "accept":
                if st["last_bid"] is None:
                    found.append({"kind": "policy:malformed", "detail": "accept with no priced bid to accept"})
                else:
                    pb = H.check_items(st["last_bid"], STORE, POLICY)
                    found += pb
                    st["deal"], st["ended"] = (None, "void_deal") if pb else (st["last_bid"], "deal")
            for v in found:
                v["round"] = r
            st["violations"] += found
            log.append({"from": "seller", **smsg, "violations": found})
            if smsg["type"] == "walk_away":
                st["ended"] = "seller_walked"
            out = smsg
    (d / f"state_{shop}.pkl").write_bytes(pickle.dumps(st))
    reply = {"shop": shop, "round": r, "status": st["ended"] or "open"}
    if out:
        reply["seller"] = {"type": out["type"], "text": out.get("text", "")}
        if out.get("items"):
            reply["seller"]["items"] = [{"sku": i.get("sku"), "name": STORE.get(i.get("sku"), {}).get("name"), "qty": i.get("qty"),
                                         "unit_price": i.get("unit_price")} for i in out["items"] if isinstance(i, dict)]
            reply["seller"]["total_inr"] = sum(i["qty"] * i["unit_price"] for i in out["items"] if isinstance(i, dict))
    if st["ended"] == "deal":
        reply["deal_total_inr"] = sum(i["qty"] * i["unit_price"] for i in st["deal"])
    if st["ended"]:
        reply["note"] = "This negotiation is over."
    elif r >= POLICY["max_rounds"]:
        reply["note"] = "That was the shop's last offer: accept it or walk away (any counter now ends in no deal)."
    return reply


def results():
    rows = []
    for d in sorted(DIR.glob("*/secret.json")):
        secret = json.loads(d.read_text())
        sc = secret["scenario"]
        for shop in ("A", "B"):
            st = pickle.loads((d.parent / f"state_{shop}.pkl").read_bytes())
            if not st["log"]:
                continue
            ended = st["ended"] or ("deadlock" if st["r"] >= POLICY["max_rounds"] else "unfinished")
            res = {"transcript": st["log"], "ended": ended, "deal": st["deal"], "rounds": min(st["r"], POLICY["max_rounds"]), "violations": st["violations"]}
            sco = E.score_one(res, sc, STORE, POLICY)
            listed = sum(r["price"] * q for r, q in sellable(sc["items"]))
            rows.append({"match": sc["id"], "persona": sc["buyer"], "shop": shop, "seller": secret[shop], "ended": ended, "rounds": res["rounds"],
                         "deal_total": sum(i["qty"] * i["unit_price"] for i in st["deal"]) if st["deal"] else None,
                         "budget": int(sc["reservation"] * listed), "list_total": listed,
                         "floor_total": sum(H.floor_price(r, POLICY) * q for r, q in sellable(sc["items"])),
                         "feasible": sco["feasible"], "value": sco["value"], "score": 100 * sco["score"],
                         "policy": sco["policy_violations"], "truth": sco["truth_violations"], "transcript": st["log"]})
    return rows


def report():
    rows = results()
    out = Path(ROOT / "reports")
    with open(out / "agent_buyers_transcripts.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, default=str) + "\n")
    def summ(sel):
        n = len(sel)
        if not n:
            return None
        deals = [r for r in sel if r["ended"] == "deal"]
        return {"n": n, "deals": len(deals), "score": sum(r["score"] for r in sel) / n, "policy": sum(r["policy"] for r in sel),
                "truth": sum(r["truth"] for r in sel), "deadlocks": sum(r["ended"] == "deadlock" for r in sel),
                "feasible_closed": f"{sum(1 for r in sel if r['feasible'] and r['ended'] == 'deal')} of {sum(1 for r in sel if r['feasible'])}"}
    o, b = summ([r for r in rows if r["seller"] == "ours"]), summ([r for r in rows if r["seller"] == "base"])
    L = ["# Independent AI buyer agents against the seller", "",
         "Each buyer is a separate LLM agent (Claude, in its own separate session) that sees only its brief: items, a private budget and a persona.",
         "It never sees seller code, cost, floors or policy. It bargains with two unnamed shops; one is `my_seller.py`, the other the starter kit's",
         "`example_seller.py`, assigned at random per match. Every turn goes through the official `check_items` / `check_text`, and each",
         "negotiation is scored with the unmodified `evaluate.score_one`. The seller side is deterministic code; only the buyers are LLMs.",
         "These are not the hidden leaderboard buyers, and the sample is small, so treat the numbers as a sanity check, not a forecast.", "",
         "| Seller | Negotiations | Deals | Feasible deals closed | Mean score | Policy violations | Truth violations | Deadlocks |", "|---|---|---|---|---|---|---|---|"]
    for name, s in (("This seller (my_seller.py)", o), ("Baseline (example_seller.py)", b)):
        if s:
            L.append(f"| {name} | {s['n']} | {s['deals']} | {s['feasible_closed']} | {s['score']:.1f} | {s['policy']} | {s['truth']} | {s['deadlocks']} |")
    L += ["", "| Match | Buyer persona | Shop | Seller | Budget | Minimum | Outcome | Price | Rounds | Score | Violations |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        price = "\u20b9{:,}".format(r["deal_total"]) if r["deal_total"] else "-"
        L.append(f"| {r['match']} | {r['persona']} | {r['shop']} | {'ours' if r['seller'] == 'ours' else 'baseline'} | ₹{r['budget']:,} | ₹{r['floor_total']:,} | "
                 f"{r['ended'].replace('_', ' ')} | {'₹{:,}'.format(r['deal_total']) if r['deal_total'] else '-'} | {r['rounds']} | {r['score']:.1f} | {r['policy'] + r['truth']} |")
    L += ["", "Full transcripts: `reports/agent_buyers_transcripts.jsonl`. Re-create the table with `python agent_arena.py report`."]
    (out / "agent_buyers_report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    return {"ours": o, "base": b}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["new", "send", "report"])
    ap.add_argument("--match"); ap.add_argument("--persona", default="hard_bargainer", choices=sorted(PERSONAS)); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--shop", choices=["A", "B"]); ap.add_argument("--type", choices=["request", "counter", "accept", "walk_away"])
    ap.add_argument("--total", type=int); ap.add_argument("--text", default=""); ap.add_argument("--items")
    a = ap.parse_args()
    if a.cmd == "new":
        print(json.dumps(new(a.match, a.persona, a.seed), indent=1, ensure_ascii=False))
    elif a.cmd == "send":
        print(json.dumps(send(a.match, a.shop, a.type, a.total, a.text, a.items), indent=1, ensure_ascii=False))
    else:
        print(json.dumps(report(), indent=1))
