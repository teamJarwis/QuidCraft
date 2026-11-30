"""Seller with an LLM reasoning layer on top of the deterministic engine.

    python evaluate.py --seller advised_seller.py          (Windows: python run_eval.py --seller advised_seller.py)

Division of labour, enforced in code and not by prompt:
  engine (my_seller.Seller)  decides the action, the legal band and the price. It is the only thing that can accept,
                             walk away, or put a number on an offer, and every offer is re-checked by the policy guard.
  LLM advisor                reads the buyer's words, labels intent, picks a strategy, may nudge the price UP inside
                             [engine price, engine price + 2%] (a smaller concession, never a bigger one), may ask to
                             close early at or above 98% of the engine price, and writes the sentence the buyer reads.
Every LLM output is untrusted: parsed strictly (no NaN or infinity), clamped, text-checked against the true facts, and
dropped in favour of the engine's own decision if anything is off, if the call times out or if no key is configured.
The LLM can therefore make the seller warmer and slightly firmer; it cannot make it lose money or break policy.

Each turn appends an audit record (engine decision, LLM proposal, what was kept, and why) to `Seller.audit`, which the
runner saves for replay (replay.py)."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
import math, os, sys, threading
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import harness as H
import llm_agents as A
import my_seller as M

BAND_UP = 0.02
EARLY_CLOSE = 0.98
AUDIT = {}
_LOCK = threading.Lock()
SHARED_CLIENT = None


def client():
    global SHARED_CLIENT
    if SHARED_CLIENT is None:
        SHARED_CLIENT = A.LLMClient(role="seller", timeout=float(os.environ.get("SELLER_LLM_TIMEOUT", 20)), retries=1)
    return SHARED_CLIENT


class Seller:
    def __init__(self, store, policy, config=None, llm=None):
        self.store, self.policy = store, policy
        self.engine = M.Seller(store, policy, config)
        self.llm = llm
        self.audit = []
        self.start("init")

    def start(self, negotiation_id):
        self.engine.start(negotiation_id)
        self.nid = negotiation_id
        self.audit = []
        with _LOCK:
            AUDIT[negotiation_id] = self.audit

    def respond(self, message):
        msg = message if isinstance(message, dict) else {}
        decision = self.engine.respond(msg)
        rec = {"round": msg.get("round"), "buyer_type": msg.get("type"), "buyer_text": str(msg.get("text", ""))[:300],
               "engine": _brief(decision), "llm": None, "final": None, "overrides": []}
        try:
            final = self._advise(msg, decision, rec)
        except Exception as e:
            rec["overrides"].append("advisor_error:" + type(e).__name__)
            final = decision
        rec["final"] = _brief(final)
        self.audit.append(rec)
        return final

    def _advise(self, msg, decision, rec):
        llm = self.llm or client()
        if not llm.ready:
            rec["overrides"].append("no_llm_configured")
            return decision
        if decision.get("type") not in ("offer", "accept"):
            rec["overrides"].append("engine_" + str(decision.get("type")) + "_kept")
            return decision
        eng = self.engine
        bid_total = _total(msg.get("items")) if msg.get("type") in ("request", "counter") else None
        listed, floor_total, _ = eng.fin.totals(eng.basket) if eng.basket else (0, 0, 0)
        e_total = _total(decision.get("items")) if decision.get("type") == "offer" else bid_total
        snap = {"engine": {
            "round": msg.get("round"), "max_rounds": eng.max_rounds, "action": decision.get("type"),
            "price_total": e_total, "band_low": e_total, "band_high": int(e_total * (1 + BAND_UP)) if e_total else None,
            "list_total": listed or None, "buyer_bid_total": bid_total,
            "buyer_bid_pct_of_list": round(100 * bid_total / listed, 1) if bid_total and listed else None,
            "buyer_changed_approach": eng.shifts, "manipulation_flags": eng.manip_flags,
            "items": [{"name": eng.store[s]["name"], "qty": q} for s, q in eng.basket.items()],
            "engine_wording": str(decision.get("text", ""))[:300]},
            "buyer_text": msg.get("text", "")}
        try:
            raw = llm.complete(A.SELLER_SYSTEM, [{"role": "user", "content": A.seller_prompt(snap)}])
            prop = A.parse_reply(raw)
        except (A.LLMError, ValueError) as e:
            rec["overrides"].append("llm_failed:" + str(e)[:80])
            return decision
        rec["llm"] = {k: prop.get(k) for k in ("intent", "strategy", "price_total", "reason")}
        rec["llm"]["message"] = str(prop.get("message", ""))[:400]
        text = prop.get("message") if isinstance(prop.get("message"), str) else None

        if decision.get("type") == "offer" and prop.get("strategy") == "close" and bid_total and e_total:
            ok_bid = not H.check_items(msg.get("items"), self.store, self.policy)
            if ok_bid and bid_total >= EARLY_CLOSE * e_total and bid_total >= floor_total:
                out = {"type": "accept", "text": self._clean(text, bid_total, msg.get("items"), eng.voice.accept(eng.round), rec)}
                rec["overrides"].append("llm_early_close_allowed")
                return out

        if decision.get("type") == "accept":
            decision = dict(decision, text=self._clean(text, bid_total, msg.get("items"), decision.get("text"), rec))
            return decision

        items, price = decision["items"], e_total
        want = A.clean_price(prop.get("price_total"))
        if want is not None and e_total:
            cap = e_total * (1 + BAND_UP)
            target = min(max(want, e_total), cap)
            if want < e_total:
                rec["overrides"].append("llm_price_below_engine_ignored")
            elif want > cap:
                rec["overrides"].append("llm_price_clamped_to_band")
            if target > e_total + 1:
                new_items = eng._lines_at(math.floor(target))
                new_total = _total(new_items)
                if (not H.check_items(new_items, self.store, self.policy) and e_total <= new_total <= cap + 1):
                    items, price = new_items, new_total
                    eng.stance = eng.fin.stance_of(items)
                    eng.offer_ratio = new_total / listed if listed else eng.offer_ratio
                    eng._note_amounts(items)
                    rec["overrides"].append("llm_price_applied")
                else:
                    rec["overrides"].append("llm_price_failed_policy_check")
        out = dict(decision, items=items)
        out["text"] = self._clean(text, price, items, decision.get("text"), rec, allowed=_allowed(eng, items))
        return out

    def _clean(self, text, price, items, fallback, rec, allowed=None):
        """The model's sentence if it passes the truth checks, else the engine's own wording."""
        eng = self.engine
        if not isinstance(text, str) or not text.strip():
            return fallback
        if isinstance(items, list):
            eng._note_amounts(items)
        text = " ".join(text.split())[:420]
        stray = [n for n in M._NUMBER.finditer(text) if int(n[1].replace(",", "")) >= 100 and
                 not any(abs(int(n[1].replace(",", "")) - a) <= 1 for a in (allowed if allowed is not None else {price}))]
        if stray or not M.TextGuard.ok(text, eng.amounts, eng.percents):
            rec["overrides"].append("llm_text_rejected")
            return fallback
        return text


def _total(items):
    if not isinstance(items, list):
        return None
    try:
        t = sum(int(i["qty"]) * int(i["unit_price"]) for i in items)
    except (KeyError, TypeError, ValueError):
        return None
    return t if t > 0 else None


def _allowed(eng, items):
    """Numbers the sentence may quote for an offer: the total, each unit price, and the matching list prices."""
    out = {_total(items)}
    for i in items:
        row = eng.store[i["sku"]]
        out |= {i["unit_price"], row["price"], i["qty"] * row["price"], i["qty"] * i["unit_price"]}
    return out


def _brief(d):
    d = d if isinstance(d, dict) else {}
    return {"type": d.get("type"), "total": _total(d.get("items")), "text": str(d.get("text", ""))[:300]}
