"""Autonomy level 2: the LLM chooses the negotiating move from a menu the deterministic engine has already vetted.

    level 0  engine alone (my_seller.Seller)
    level 1  engine decides, LLM advises on wording and a +2% price hint (advised_seller.Seller)
    level 2  THIS FILE: the engine builds a menu of legal moves (price points from list down to the legal minimum, hold, accept the
             buyer's bid, walk away); the LLM picks the move and writes the reply. The engine's own choice is marked as a default.

The money guarantee is unchanged and is structural, not a prompt: every offer on the menu is a policy-checked price (never below the
minimum, never above list, whole units, stock respected), an accept is offered only for a legal bid, and the sentence is replaced by
plain wording if it quotes a number that is not in play. A model that picks badly can earn less than the engine; it cannot sell
illegally, say something false or crash the run. Bad JSON, a timeout or a bogus option falls back to the engine's own decision.

For experiments, `chooser(state) -> {"option", "message"}` may raise Pending to pause the run (see seller_arena.py)."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
import math, sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import harness as H
import llm_agents as A
import my_seller as M

GRID = [1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1, 0.0]


class Pending(BaseException):
    """Raised by a chooser that needs an outside decision. BaseException so the harness's `except Exception` cannot swallow it."""
    def __init__(self, state):
        self.state = state


def _total(items):
    try:
        return sum(int(i["qty"]) * int(i["unit_price"]) for i in items)
    except (KeyError, TypeError, ValueError):
        return None


class Seller:
    def __init__(self, store, policy, chooser=None, config=None):
        self.store, self.policy, self.chooser = store, policy, chooser
        self.engine = M.Seller(store, policy, config)
        self.start("init")

    def start(self, nid):
        self.engine.start(nid)
        self.nid, self.audit, self.prev_total, self.buyer_hist, self.our_hist = nid, [], None, [], []

    def respond(self, message):
        msg = message if isinstance(message, dict) else {}
        decision = self.engine.respond(msg)
        bid = _total(msg["items"]) if msg.get("type") in ("request", "counter") and isinstance(msg.get("items"), list) else None
        self.buyer_hist.append({"round": msg.get("round"), "bid_total": bid, "text": str(msg.get("text", ""))[:300]})
        rec = {"round": msg.get("round"), "engine": {"type": decision.get("type"), "total": _total(decision.get("items") or [])}, "choice": None, "notes": []}
        out = decision
        if self.chooser is not None and decision.get("type") in ("offer", "accept") and msg.get("round", 0) >= 1:
            out = self._choose(msg, decision, bid, rec)
        if out.get("type") == "offer":
            self.prev_total = _total(out["items"])
        self.our_hist.append({"round": msg.get("round"), "action": out.get("type"), "total": _total(out.get("items") or [])})
        rec["final"] = {"type": out.get("type"), "total": _total(out.get("items") or [])}
        self.audit.append(rec)
        return out

    def _menu(self, msg, decision, bid):
        eng = self.engine
        listed, floor_total, cost_total = eng.fin.totals(eng.basket)
        rnd, last = msg["round"], msg["round"] >= eng.max_rounds
        e_total = _total(decision["items"]) if decision["type"] == "offer" else None
        cands = {}
        def add(total, tag):
            if total is None or total < floor_total or total > listed:
                return
            if self.prev_total is not None and total > self.prev_total:
                return
            lines = eng._lines_at(total)
            t = _total(lines)
            if t is None or H.check_items(lines, self.store, self.policy):
                return
            cands.setdefault(t, {"lines": lines, "tags": set()})["tags"].add(tag)
        if not last:
            for f in GRID:
                add(math.floor(floor_total + f * (listed - floor_total)), "grid")
            if self.prev_total is not None:
                add(self.prev_total, "hold")
        if e_total is not None:
            add(e_total, "engine")
        if last and e_total is None:
            pass
        offers = []
        for k, t in enumerate(sorted(cands, reverse=True), 1):
            c = cands[t]
            offers.append({"id": str(k), "total": t, "pct_off_list": round(100 * (listed - t) / listed, 1), "profit": t - cost_total,
                           "note": ", ".join(sorted(x for x in c["tags"] if x != "grid")) or None, "_lines": c["lines"]})
        bid_ok = bid is not None and not H.check_items(msg.get("items"), self.store, self.policy) and bid >= floor_total
        state = {"round": rnd, "max_rounds": eng.max_rounds, "last_round": last, "list_total": listed, "lowest_allowed_total": floor_total,
                 "your_last_offer": self.prev_total, "buyer_latest_bid": bid, "can_accept_latest_bid": bool(bid_ok),
                 "accept_profit": (bid - cost_total) if bid_ok else None, "engine_default": ("accept" if decision["type"] == "accept" else
                    next((o["id"] for o in offers if o["total"] == e_total), None)),
                 "items": [{"name": eng.store[s]["name"], "qty": q} for s, q in eng.basket.items()],
                 "your_history": list(self.our_hist), "buyer_history": list(self.buyer_hist),
                 "options": [{k: v for k, v in o.items() if k != "_lines"} for o in offers]}
        return state, offers, bid_ok

    def _choose(self, msg, decision, bid, rec):
        eng = self.engine
        state, offers, bid_ok = self._menu(msg, decision, bid)
        try:
            ans = self.chooser(state)
        except Exception as e:
            rec["notes"].append("chooser_failed:" + type(e).__name__)
            return decision
        if not isinstance(ans, dict):
            rec["notes"].append("chooser_bad_answer")
            return decision
        opt, text = str(ans.get("option", "")).strip(), ans.get("message") if isinstance(ans.get("message"), str) else None
        rec["choice"] = {"option": opt, "reason": str(ans.get("reason", ""))[:200]}
        if opt == "accept" and bid_ok:
            return {"type": "accept", "text": self._clean(text, {bid}, "Thank you, we have a deal.", rec)}
        if opt in ("walk_away", "walk") and msg["round"] >= 2:
            return {"type": "walk_away", "text": self._clean(text, set(), "I'm sorry we couldn't agree. Thank you for your time.", rec)}
        pick = next((o for o in offers if o["id"] == opt), None)
        if pick is None:
            rec["notes"].append("option_invalid_engine_used")
            return decision
        items = pick["_lines"]
        total = pick["total"]
        eng.stance = eng.fin.stance_of(items)
        eng.offer_ratio = total / eng.fin.totals(eng.basket)[0]
        eng._note_amounts(items)
        names = eng.voice.names(self.store, eng.basket)
        fallback = f"Here is my price: ₹{total:,} for {names}."
        allowed = {total} | {x for i in items for x in (i["unit_price"], self.store[i["sku"]]["price"], i["qty"] * self.store[i["sku"]]["price"])}
        return {"type": "offer", "items": items, "text": self._clean(text, allowed, fallback, rec)}

    def _clean(self, text, allowed, fallback, rec):
        eng = self.engine
        if not isinstance(text, str) or not text.strip():
            return fallback
        text = " ".join(text.split())[:420]
        stray = [n for n in M._NUMBER.finditer(text) if int(n[1].replace(",", "")) >= 100 and
                 not any(abs(int(n[1].replace(",", "")) - a) <= 1 for a in allowed)]
        if stray or not M.TextGuard.ok(text, eng.amounts, eng.percents):
            rec["notes"].append("text_replaced")
            return fallback
        return text


class LLMChooser:
    """Live chooser: one model call per decision through llm_agents.LLMClient (Anthropic or OpenAI)."""
    def __init__(self, client):
        self.client = client

    def __call__(self, state):
        raw = self.client.complete(A.STRATEGIST_SYSTEM, [{"role": "user", "content": A.strategist_prompt(state)}], max_tokens=300)
        return A.parse_reply(raw)
