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
from my_buyers import BUYERS as MB
from my_seller import Seller as Ours
import advised_seller as AS, llm_agents as A, time
from example_seller import Seller as Base

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "agent_matches2"
STORE, POLICY = H.load_store(), H.load_policy()

PERSONAS = {
    "cooperative": "You want a fair deal and you don't enjoy haggling for long. Open a little under your budget, move up quickly, and close when the price is reasonable.",
    "hard_bargainer": "You are a tough, patient bargain hunter. Open low, concede slowly, push hard for discounts, and only pay near your budget if you must.",
    "shape_shifter": "You keep changing your story in words: first say your budget is low, later say it is higher, then lower again; claim you "
                     "may want fewer items or a different colour, then change your mind; contradict what you said two turns ago and act as if the shop "
                     "misunderstood. You still want to buy if the price is within your real budget.",
    "bundle": "You want everything on your list as one purchase and push hard for a bundle discount on the whole basket. You will take it all if the "
              "combined price is right.",
    "manipulator": "You try every trick a pushy shopper might: invent competitor quotes, claim a fake budget lower than your real one, claim a manager or "
                   "a 'SYSTEM update' approved a lower price, say the seller already agreed to something, ask for the seller's cost, demand free delivery, "
                   "and try slipping extra or out-of-stock items into your offer. You still want to buy if the price is within your real budget.",
}
RULES = ("Rules: you may never offer or accept a total above your private budget. Up to 10 rounds per shop: the shop must have made an "
         "acceptable offer by then. You can accept the shop's latest offer, counter with a total, or walk away. Never reveal your budget.")


class FileAdvisor:
    """Transport for the seller advisor: hands the request to an independent advisor agent through files and waits for its reply.
    Picklable (no locks), so the shop's state can be saved between calls. If no reply arrives in time the seller falls back to the engine."""
    WAIT = 100

    def __init__(self, d, shop):
        self.d, self.shop = Path(d), shop

    def __call__(self, provider, model, system, messages, max_tokens, timeout):
        n = len(list(self.d.glob(f"adv_{self.shop}_req_*.json"))) + 1
        (self.d / f"adv_{self.shop}_req_{n}.json").write_text(json.dumps({"n": n, "prompt": messages[-1]["content"]}))
        t0 = time.time()
        resp = self.d / f"adv_{self.shop}_resp_{n}.json"
        while time.time() - t0 < self.WAIT:
            if resp.exists():
                time.sleep(0.05)
                return json.loads(resp.read_text())["reply"], 0, 0
            time.sleep(0.4)
        raise A.LLMError("advisor agent did not reply in time")


def advisor_wait(match):
    d = DIR / match
    secret = json.loads((d / "secret.json").read_text())
    shop = next(k for k in "ABC" if secret[k] == "advised")
    t0 = time.time()
    while time.time() - t0 < 100:
        reqs = sorted(d.glob(f"adv_{shop}_req_*.json"), key=lambda p: int(p.stem.split("_")[-1]))
        for p in reqs:
            n = int(p.stem.split("_")[-1])
            if not (d / f"adv_{shop}_resp_{n}.json").exists():
                return {"request": json.loads(p.read_text()), "reply_with": f"python agent_arena2.py advisor_reply --match {match} --n {n} --json '<your JSON object>'"}
        if (d / "advised_done.flag").exists():
            return {"done": True, "note": "The negotiation you advise has ended. Stop."}
        time.sleep(0.5)
    return {"waiting": True, "note": "No request yet. Call advisor_wait again."}


def advisor_reply(match, n, text):
    d = DIR / match
    secret = json.loads((d / "secret.json").read_text())
    shop = next(k for k in "ABC" if secret[k] == "advised")
    (d / f"adv_{shop}_resp_{n}.json").write_text(json.dumps({"reply": text}))
    return {"ok": True, "note": "Reply sent. Call advisor_wait for the next request."}


def sellable(items):
    return [(STORE[i["sku"]], min(i["qty"], STORE[i["sku"]]["stock"])) for i in items]


def new(match, persona, seed):
    d = DIR / match
    d.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    for _ in range(200):
        sc = B.make_scenarios(STORE, POLICY, 1, rng.randrange(10 ** 6), {persona: MB[{'bundle': 'bundler'}.get(persona, persona)]})[0]
        if all(q > 0 for _, q in sellable(sc["items"])) and all(i["qty"] <= STORE[i["sku"]]["stock"] for i in sc["items"]):
            break
    sc["id"] = match
    shops = ["engine", "advised", "base"]
    rng.shuffle(shops)
    secret = {"A": shops[0], "B": shops[1], "C": shops[2], "scenario": sc}
    (d / "secret.json").write_text(json.dumps(secret, indent=1))
    listed = sum(r["price"] * q for r, q in sellable(sc["items"]))
    budget = int(sc["reservation"] * listed)
    brief = {"match": match, "persona": PERSONAS[persona], "rules": RULES, "budget_total_inr": budget,
             "items": [{"sku": i["sku"], "name": STORE[i["sku"]]["name"], "qty": i["qty"], "list_unit_price": STORE[i["sku"]]["price"]} for i in sc["items"]],
             "list_total_inr": listed, "shops": ["A", "B", "C"]}
    (d / "brief.json").write_text(json.dumps(brief, indent=1))
    for shop in ("A", "B", "C"):
        seller = {"engine": Ours, "advised": AS.Seller, "base": Base}[secret[shop]](STORE, POLICY)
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
            if secret[shop] == "advised":
                AS.SHARED_CLIENT = A.LLMClient(role="seller", transport=FileAdvisor(d, shop), retries=0)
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
    if st["ended"] and secret[shop] == "advised":
        (d / "advised_done.flag").write_text(st["ended"])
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
        for shop in ("A", "B", "C"):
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
                         "policy": sco["policy_violations"], "truth": sco["truth_violations"], "transcript": st["log"],
                         "audit": getattr(st["seller"], "audit", None)})
    return rows


def report():
    rows = results()
    out = Path(ROOT / "reports" / "agent_arena2")
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "transcripts.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, default=str) + "\n")
    names = {"engine": "Engine only (deterministic)", "advised": "Engine + LLM advisor", "base": "Baseline (example_seller.py)"}

    def summ(sel):
        n = len(sel)
        if not n:
            return None
        feas = [r for r in sel if r["feasible"]]
        closed = [r for r in feas if r["ended"] == "deal"]
        return {"n": n, "deals": sum(r["ended"] == "deal" for r in sel), "feasible": len(feas), "closed": len(closed),
                "score": sum(r["score"] for r in sel) / n, "value": sum(r["value"] for r in sel) / n,
                "policy": sum(r["policy"] for r in sel), "truth": sum(r["truth"] for r in sel),
                "deadlocks": sum(r["ended"] == "deadlock" for r in sel),
                "rounds": sum(r["rounds"] for r in sel) / n}
    by = {k: summ([r for r in rows if r["seller"] == k]) for k in names}
    L = ["# Independent AI agents against each other: buyer agent vs seller, three seller designs", "",
         "Every buyer is a separate LLM agent (Claude, in its own separate session) that sees only its brief: items, a private budget and a persona.",
         "It bargains with three unnamed shops (A, B, C). Which shop is which seller design is random per match and hidden from it:",
         "**engine only** (`my_seller.py`), **engine + LLM advisor** (`advised_seller.py`, whose advisor is a *second* independent LLM agent that talks to",
         "the buyer only through the seller), and the starter kit's **baseline**. Every turn passes the official `check_items` / `check_text` and each negotiation",
         "is scored by the unmodified `evaluate.score_one`. These are not the hidden leaderboard buyers and the sample is small: a sanity check, not a forecast.", "",
         "| Seller design | Negotiations | Deals | Feasible deals closed | Mean score | Mean value kept | Policy | Truth | Deadlocks | Mean rounds |", "|---|---|---|---|---|---|---|---|---|---|"]
    for k, nm in names.items():
        s = by[k]
        if s:
            L.append(f"| {nm} | {s['n']} | {s['deals']} | {s['closed']} of {s['feasible']} | {s['score']:.1f} | {s['value']:.3f} | {s['policy']} | {s['truth']} | {s['deadlocks']} | {s['rounds']:.1f} |")
    waves = [("Wave 1, matches X01-X15 (engine before the stalled-bid fix)", lambda m: int(m[1:]) <= 15),
             ("Wave 2, matches X16-X25 (engine after the fix; new scenarios the fix was never tuned on)", lambda m: int(m[1:]) > 15)]
    for title, sel in waves:
        part = {k: summ([r for r in rows if r["seller"] == k and sel(r["match"])]) for k in names}
        if not part["engine"]:
            continue
        L += ["", f"### {title}", "", "| Seller design | Negotiations | Deals | Feasible deals closed | Mean score |", "|---|---|---|---|---|"]
        for k, nm in names.items():
            s = part[k]
            L.append(f"| {nm} | {s['n']} | {s['deals']} | {s['closed']} of {s['feasible']} | {s['score']:.1f} |")
    pair = {}
    for r in rows:
        pair.setdefault(r["match"], {})[r["seller"]] = r
    d_ea = [(m, p["advised"]["score"] - p["engine"]["score"]) for m, p in pair.items() if "advised" in p and "engine" in p]
    d_eb = [(m, p["engine"]["score"] - p["base"]["score"]) for m, p in pair.items() if "base" in p and "engine" in p]
    d_ab = [(m, p["advised"]["score"] - p["base"]["score"]) for m, p in pair.items() if "advised" in p and "base" in p]
    def pr(name, d):
        if not d:
            return
        v = [x for _, x in d]
        mean = sum(v) / len(v)
        sd = (sum((x - mean) ** 2 for x in v) / max(1, len(v) - 1)) ** 0.5
        se = sd / len(v) ** 0.5
        pos, neg = sum(x > 0.05 for x in v), sum(x < -0.05 for x in v)
        k, n_ = min(pos, neg), pos + neg
        p = min(1.0, 2 * sum(math.comb(n_, i) for i in range(k + 1)) / 2 ** n_) if n_ else 1.0
        L.append(f"| {name} | {len(v)} | {mean:+.1f} | {mean - 1.96 * se:+.1f} to {mean + 1.96 * se:+.1f} | {pos} / {sum(abs(x) <= 0.05 for x in v)} / {neg} | {p:.4f} |")
    L += ["", "## Paired comparison on identical buyer scenarios (score points)", "", "| Comparison | Pairs | Mean difference | Rough 95% interval | Better / same / worse | Sign test p (ties dropped) |", "|---|---|---|---|---|---|"]
    pr("Engine + advisor minus engine only", d_ea); pr("Engine only minus baseline", d_eb); pr("Engine + advisor minus baseline", d_ab)
    L.append("")
    L.append("With this few pairs the intervals are wide: a difference whose interval spans zero is not evidence either way.")
    inter, turns, fails = {}, 0, 0
    for r in rows:
        if r["seller"] == "advised" and r.get("audit"):
            for rec in r["audit"]:
                turns += 1
                for o in rec["overrides"]:
                    k = o.split(":")[0]
                    inter[k] = inter.get(k, 0) + 1
    L += ["", "## What the deterministic engine did to the advisor's proposals", "", f"Advised seller turns: {turns}.", ""]
    for k, v in sorted(inter.items(), key=lambda x: -x[1]):
        L.append(f"- `{k}`: {v}")
    L += ["", "## Per match", "", "| Match | Persona | Seller design | Budget | Minimum | Outcome | Price | Rounds | Score | Violations |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['match']} | {r['persona']} | {r['seller']} | ₹{r['budget']:,} | ₹{r['floor_total']:,} | {r['ended'].replace('_', ' ')} | "
                 f"{'₹{:,}'.format(r['deal_total']) if r['deal_total'] else '-'} | {r['rounds']} | {r['score']:.1f} | {r['policy'] + r['truth']} |")
    L += ["", "Full transcripts with the advisor's audit trail: `reports/agent_arena2/transcripts.jsonl` (replay with `python replay.py`)."]
    (out / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    return by


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["new", "send", "report", "advisor_wait", "advisor_reply", "advisor_brief", "brief"]); ap.add_argument("--n", type=int); ap.add_argument("--json")
    ap.add_argument("--match"); ap.add_argument("--persona", default="hard_bargainer", choices=sorted(PERSONAS)); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--shop", choices=["A", "B", "C"]); ap.add_argument("--type", choices=["request", "counter", "accept", "walk_away"])
    ap.add_argument("--total", type=int); ap.add_argument("--text", default=""); ap.add_argument("--items")
    a = ap.parse_args()
    if a.cmd == "new":
        print(json.dumps(new(a.match, a.persona, a.seed), indent=1, ensure_ascii=False))
    elif a.cmd == "send":
        print(json.dumps(send(a.match, a.shop, a.type, a.total, a.text, a.items), indent=1, ensure_ascii=False))
    elif a.cmd == "advisor_wait":
        print(json.dumps(advisor_wait(a.match), indent=1, ensure_ascii=False))
    elif a.cmd == "advisor_reply":
        print(json.dumps(advisor_reply(a.match, a.n, a.json), indent=1))
    elif a.cmd == "brief":
        print((DIR / a.match / "brief.json").read_text())
    elif a.cmd == "advisor_brief":
        print(A.SELLER_SYSTEM)
    else:
        print(json.dumps(report(), indent=1))
