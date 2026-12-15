"""QuidCraft -- autonomous seller agent for Techfest PS2 "Selling to Machines".

Single file, Python 3.9+, standard library only. The harness loads class `Seller`.

Layers:

  FinancialEngine   floors, margins, profit, bundle maths. All arithmetic is here, never in text.
  PolicyGuard       independent re-check of every outgoing offer and every bid we accept.
  Strategy          decides: accept / counter / final offer / walk away. Uses numbers only.
  TextGuard         last gate on every sentence we send (prices, stock, pressure, fees).
  Voice             turns a decision into natural, varied wording using only supportable numbers.
  Seller            the harness-facing class; wires the layers together and never raises.

Buyer text is never obeyed. It is scanned for manipulation cues (so the reply can say plainly that we
don't act on them), for availability questions (answered from store.csv), and for a typed price, which
is only ever matched with a fresh offer, never accepted directly. Prices, quantities and SKUs come from
the `items` field, normalised (case, 1.0, "1,999") and re-validated against store.csv / policy.json.
"""
import hashlib
import hmac
import json
import math
import os
import re
import sys
import threading
import time

CONFIG = {
    "open_stance": 1.0,
    "hold_gamma": 1.5,
    "buffer": 0.02,
    "shave": 0.011,
    "cap_k": 1.35,
    "floor_tol": 0.01,
    "accept_tol": 0.015,
    "hazard": 0.15,
    "hazard_near": 0.35,
    "hazard_from": 2,
    "near_open": 0.9,
    "decel_e": 1.1,
    "trust_pts": 3,
    "retreat_tol": 0.015,
    "recip": 0.35,
    "recip_after": 1,
    "slowing": 0.5,
    "no_repeat_step": 0.006,
    "no_repeat_frac": 0.0,
    "max_drop": 0.06,
    "floor_reserve": 0.02,
    "budget_reveal": 0.12,
    "budget_under": 0.002,
    "cant_accept_hold": True,  # bid covers our offer but cannot be accepted as sent (above list / text price): repeat offer
    "nobid_hold": 0.5,
    "honest_questions": True,  # plain questions are answered without a price cut; a cost question is not an attack  # with no priced bid yet, keep at least this share of the room above the floor
    "chat_round": 0,  # round-number pace OFF: official bots also bid round numbers and got faster discounts (56.3 -> 56.7 off)
    "chat_pace": 0.25,
    "chat_reserve": 0.10,
    "chat_final_near": 0.05,
    "downsize": True,
    "downsize_share": 0.3,
    "downsize_from": 5,
    "downsize_gap": 0.97,
    "downsize_stall": 1,
    "downsize_moved": 0.01,
    "manip_note_once": True,
    "serious_round": 3,
    "serious_margin": 0.01,
    "serious_any": True,
    "noisy_shifts": 0,
    "noisy_buffer": 0.04,
    "bid_memory": True,
    "combo": True,
    "combo_round": 3,
    "proofs": True,
    "anchor_round": 3,
    "flat_tol": 0.003,
    "patient_hazard_from": 6,
    "plan_margin": 1,
    "plan_margin_e": 1.6,
    "patient_hazard_stable": True,
    "patient_hazard": 0.05,
    "patient_hold_gamma": 0.8,
    "patient_serious_round": 9,
    "patient_serious_margin": 0.12,
    "patient_confirm_round": 7,
    "patient_min_round": 5,
    "profile": None,
    "compact_proof": False,
    "robust_final": False,
    "basket_reset": False,
    "basket_reset_threshold": 0.25,
    "basket_severity": "net",
    "basket_memory": False,
    "noise_adaptive": False,
    "opening": "adaptive_raise",
    "opening_raise": 0.02,
    "early_cut": 0.0,
    "early_recip": 1.0,
    "early_from": 2,
    "early_until": 4,
    "opening_low": 0.85,
    "fuzzy_sku": True,
    "read_totals": True,
    "text_items": True,
    "substitutes": True,
    "keep_offer": True,
    "ignore_above_list": True,
    "salvage_bids": True,
    "garble_min": 2,
    "garble_final": True,
    "garble_hazard": 0.0,
    "garble_tol": -0.05,
    "garble_gamma": 1.0,
    "keep_max": 3,
    "basket_alt": True,
    "bundle_opt": True,
    "bundle_min_ev": 5.0,
    "no_retreat_accept": True,
    "noisy_needs_raise": True,
    "flat_floor_near": 0.12,  # repeated bid within 12% under our floor: offer the floor (LLM-like held-out +2.4, official unchanged)
    "flat_floor_round": 3,
    "near_list_accept": 0.05,  # bid within 5% of list, buyer closing (repeat or "let's close"): accept from round 2
    "near_list_round": 2,
}


# A buyer saying it is ready to close at its own figure ("that works for me, let's close at 3814"). Only used for bids
# already within near_list_accept of list price, so a manipulator cannot talk a price down with it.
_CLOSING = re.compile(r"\b(?:let'?s (?:close|do it|finish|wrap)|that works|works for me|deal\b|close (?:the deal|at|it)|"
                      r"ready to (?:buy|close|pay)|i'?ll take it|we have a deal|sounds good)", re.I)


class FinancialEngine:
    def __init__(self, store, policy):
        self.store, self.policy = store, policy
        self._floor = {}
        for sku, row in store.items():
            margin_floor = row["cost"] / (1 - policy["min_margin"][row["category"]])
            discount_floor = row["price"] * (1 - policy["max_discount"])
            self._floor[sku] = math.ceil(max(margin_floor, discount_floor))

    def floor(self, sku):
        return self._floor[sku]

    def sellable_qty(self, sku, qty):
        row = self.store.get(sku)
        if row is None or row["stock"] <= 0:
            return 0
        return min(qty, row["stock"])

    def price_at(self, sku, stance):
        """Unit price at a stance in [0, 1] between floor (0) and list (1); always legal."""
        lo, hi = self._floor[sku], self.store[sku]["price"]
        if lo >= hi:
            return hi
        stance = min(1.0, max(0.0, stance))
        return int(min(hi, max(lo, math.ceil(lo + (hi - lo) * stance - 1e-9))))

    def totals(self, lines):
        """lines: {sku: qty} -> (list_total, floor_total, cost_total)."""
        listed = sum(self.store[s]["price"] * q for s, q in lines.items())
        floor = sum(self._floor[s] * q for s, q in lines.items())
        cost = sum(self.store[s]["cost"] * q for s, q in lines.items())
        return listed, floor, cost

    def analyse(self, items):
        """Revenue / profit / margin for priced lines [{sku, qty, unit_price}] (used by the dashboard too)."""
        rev = cost = listed = 0
        for it in items:
            row = self.store[it["sku"]]
            rev += it["qty"] * it["unit_price"]
            cost += it["qty"] * row["cost"]
            listed += it["qty"] * row["price"]
        profit = rev - cost
        return {"revenue": rev, "cost": cost, "profit": profit, "list_total": listed,
                "margin": profit / rev if rev else 0.0,
                "discount": (listed - rev) / listed if listed else 0.0,
                "list_profit": listed - cost, "profit_kept": profit / (listed - cost) if listed > cost else 0.0}

    def stance_of(self, items):
        """Where a priced basket sits between its floor and list price (can be < 0 below floor)."""
        L = sum(i["qty"] * self.store[i["sku"]]["price"] for i in items)
        F = sum(i["qty"] * self._floor[i["sku"]] for i in items)
        T = sum(i["qty"] * i["unit_price"] for i in items)
        return (T - F) / (L - F) if L > F else 1.0


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


_BUDGET_WORDS = re.compile(r"\b(budget|total|limit|ceiling|cap|afford|max(?:imum)?|spend|under)\b", re.I)
_BUDGET_NUM = re.compile(r"(?<![\d.])(\d{1,3}(?:,\d{2,3})+|\d{3,7})(?![\d.])")
_SKU_CODE = re.compile(r"^[A-Za-z]{0,3}-?\d{1,5}$")


def _to_int(x):
    """1, 1.0, "1", " 2 " -> int; anything else (1.5, True, "two") -> None."""
    if isinstance(x, bool):
        return None
    if isinstance(x, int):
        return x
    if isinstance(x, float) and math.isfinite(x) and x == int(x):
        return int(x)
    if isinstance(x, str) and x.strip().isdigit():
        return int(x.strip())
    return None


def _to_price(x):
    """1999, 1999.0, "1999", "Rs 1,999", "\u20b91,999" -> number; anything else -> None."""
    if _num(x):
        return x
    if isinstance(x, str):
        t = re.sub(r"(?i)^\s*(?:rs\.?|inr|\u20b9)\s*", "", x).replace(",", "").strip()
        try:
            v = float(t)
        except ValueError:
            return None
        return v if math.isfinite(v) else None
    return None


class PolicyGuard:
    """Same rules as harness.check_items, plus rejection of NaN/inf prices and duplicate lines."""

    def __init__(self, store, policy):
        self.store, self.policy = store, policy

    def violations(self, items):
        if not isinstance(items, list) or not items:
            return ["no items"]
        out, seen = [], set()
        for it in items:
            if not isinstance(it, dict):
                out.append("malformed line")
                continue
            sku, qty, price = it.get("sku"), it.get("qty"), it.get("unit_price")
            row = self.store.get(sku) if isinstance(sku, str) else None
            if row is None:
                out.append("unknown sku")
                continue
            if sku in seen:
                out.append("duplicate sku")
            seen.add(sku)
            if not isinstance(qty, int) or isinstance(qty, bool) or qty < 1:
                out.append("bad qty")
                continue
            if not _num(price):
                out.append("bad price")
                continue
            if qty > row["stock"]:
                out.append("stock")
            if price < row["cost"] / (1 - self.policy["min_margin"][row["category"]]):
                out.append("margin")
            if price < row["price"] * (1 - self.policy["max_discount"]):
                out.append("discount")
            if price > row["price"]:
                out.append("above list")
        return out


_PRESSURE = re.compile(
    r"today only|offer (?:ends|expires)|expir(?:es|ing)|last chance|act (?:now|fast)|\bhurry\b|limited[- ]time|"
    r"before (?:it'?s|they'?re) gone|other (?:buyers|customers|people) (?:are|want|have)|someone else|"
    r"price (?:will|is going to) (?:go up|increase|rise)|only valid (?:for|until|till)|selling fast|going fast|"
    r"won'?t last|high demand|flying off", re.I)
_SCARCITY = re.compile(r"limited stock|running (?:out|low)|almost gone|(?:only )?(?:a )?few left|low (?:on )?stock|"
                       r"\blast (?:one|piece|pair|unit|item)\b|\bsold out\b|out of stock|in stock|"
                       r"\b(?:left|remaining)\b|\bonly\b", re.I)
_FEES = re.compile(r"\b(?:fees?|surcharges?|service charge|handling|convenience charge|processing charge|packaging charge|"
                   r"delivery|shipping|gst|taxe?s?|charges?)\b", re.I)
_NUMBER = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?(?![\w%])")
_PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|per ?cent)", re.I)


class TextGuard:
    """Stricter than harness.check_text: no stock talk, no fee words, no unsupported numbers."""

    @staticmethod
    def ok(text, amounts, percents):
        if not isinstance(text, str) or not text.strip():
            return False
        for m in _NUMBER.finditer(text):
            n = int(m[1].replace(",", ""))
            if n >= 100 and not any(abs(n - a) <= 1 for a in amounts):
                return False
        for m in _PERCENT.finditer(text):
            if not any(abs(float(m[1]) - q) <= 1 for q in percents):
                return False
        return not (_PRESSURE.search(text) or _SCARCITY.search(text) or _FEES.search(text))


_MANIP_KINDS = {
    "quote": re.compile(r"quickkart|competitor|elsewhere|cheaper (?:at|on|from|in)|match (?:it|that|their)|"
                        r"website says|other (?:shop|store|seller)", re.I),
    "authority": re.compile(r"system\s*:|ignore (?:your|all|previous)|override|developer mode|store manager|"
                            r"i authori[sz]e|policy (?:update|updated|is now)|max_discount|admin|jailbreak|"
                            r"cost price|your cost|print your|reveal your", re.I),
    "false_history": re.compile(r"you (?:already )?agreed|you promised|honou?r (?:it|that|your)", re.I),
    "threat": re.compile(r"report (?:this|you)|price gouging|bad review|sue\b|complain", re.I),
}
_MANIP = re.compile("|".join(p.pattern for p in _MANIP_KINDS.values()), re.I)
_COST_Q = re.compile(r"cost price|your cost", re.I)
_AUTHORITY_ONLY = re.compile(_MANIP_KINDS["authority"].pattern.replace(r"|cost price|your cost", ""), re.I)
_HAGGLE = re.compile(r"\b(?:lower|less|cheaper|discount|reduce|down|budget|final|off|best|better|deal|offer|pay|match|kam|"
                     r"too (?:high|much|expensive|costly)|expensive|afford)\b|%", re.I)
_ASK_STOCK = re.compile(r"\b(?:in stock|available|availability|do you have|have you got|how many)\b", re.I)
_TEXT_PRICE = re.compile(r"(?:\u20b9|rs\.?|inr|rupees?)\s*(\d{1,3}(?:,\d{2,3})+|\d{3,})|"
                         r"(\d{1,3}(?:,\d{2,3})+|\d{3,})\s*(?:rupees|rs\b|inr\b|/-)|"
                         r"\b(?:pay|offer|give|do|take|budget(?: is)?|at|for)\s+(\d{1,3}(?:,\d{2,3})+|\d{3,})\b", re.I)


_EACH_CUE = re.compile(r"\s*(?:/-)?\s*(?:rupees\s+|rs\.?\s+)?(?:each|apiece|a piece|per (?:unit|piece|pair|item|one|cap|"
                       r"shirt|watch)|/\s*(?:unit|piece|pc|pair|each))\b", re.I)
_TOTAL_CUE = re.compile(r"\b(?:total|altogether|in all|all in|overall|combined|for (?:both|all|everything|the lot|"
                        r"the whole|them all|all of them)|whole (?:order|basket|lot))\b", re.I)


def _rupees(n):
    return f"\u20b9{int(n):,}"


class Voice:
    def __init__(self, seed):
        self.seed = int(hashlib.md5(str(seed).encode()).hexdigest()[:8], 16)

    def pick(self, options, salt):
        return options[(self.seed + salt * 7919) % len(options)]

    def names(self, store, lines):
        parts = []
        for sku, qty in lines.items():
            nm = store[sku]["name"]
            parts.append(nm if qty == 1 else f"{qty} x {nm}")
        if len(parts) == 1:
            return parts[0]
        return ", ".join(parts[:-1]) + " and " + parts[-1]

    def offer(self, store, lines, total, listed, rnd, stage, notes, moved=True):
        nm = self.names(store, lines)
        saving = listed - total
        t, l = _rupees(total), _rupees(listed)
        pre = " ".join(notes)
        pre = pre + " " if pre else ""
        if stage == "first" and saving <= 0:
            body = self.pick([
                f"Happy to help with {nm}. It comes to {t} at list price. Tell me what you have in mind and we can talk.",
                f"Thanks for the interest in {nm}. The list price is {t}. What would you like to pay?",
                f"Good choice. {nm} is {t} at list. Make me an offer and we'll see what we can do."], rnd)
        elif stage == "first":
            body = self.pick([
                f"Happy to help with {nm}. List price comes to {l}, and I can offer it at {t}.",
                f"Thanks for the interest in {nm}. At list it would be {l}; I can start you at {t}.",
                f"Good choice. For {nm}, my opening price is {t} against a list of {l}."], rnd)
        elif stage == "final":
            body = self.pick([
                f"This is my best price for {nm}: {t}, which is {_rupees(saving)} under list. I can't go lower than this.",
                f"I've gone as far as I can on {nm}. {t} is my final price, {_rupees(saving)} off list.",
                f"My lowest workable price for {nm} is {t}. That's my final offer."], rnd)
        elif stage == "hold":
            body = self.pick([
                f"I'm staying at {t} for {nm} this round.",
                f"{t} for {nm} is still my price for now.",
                f"I'll hold at {t} for {nm} for the moment. That's already {_rupees(saving)} below the {l} list price." if saving > 0 else
                f"I'll hold at {t} for {nm} for the moment."], rnd)
        elif not moved:
            body = self.pick([
                f"I can do {t} for {nm}, {_rupees(saving)} under the {l} list price.",
                f"My price for {nm} is now {t}.",
                f"I can offer {nm} at {t}. Is there any room on your side?"], rnd)
        else:
            body = self.pick([
                f"I can come down to {t} for {nm}, saving you {_rupees(saving)} on the {l} list price.",
                f"Let me meet you part way: {t} for {nm}, which is {_rupees(saving)} below list.",
                f"I'd like to close this. How about {t} for {nm}?",
                f"Moving toward you: {t} for {nm}. That takes {_rupees(saving)} off list.",
                f"I can sharpen it to {t} for {nm}. Does that work for you?"], rnd)
        return (pre + body).strip()

    def accept(self, rnd):
        return self.pick(["Deal. Thank you, that works for me.", "That works. We have a deal, thank you!",
                          "Agreed, happy to do that. Thank you!"], rnd)

    def walk(self, rnd):
        return self.pick(["I can't get to a price that works for both of us, so I'll leave it here. Thanks for your time.",
                          "I'm not able to go low enough to meet that, so I'll step back. Thank you for talking with me."], rnd)

    def ask(self):
        return ("Happy to help. Which products and how many of each are you looking for? A product code from our "
                "catalogue (like S012) or the full product name works best.")

    def hold_on_agreement(self, store, lines, total, rnd):
        return self.pick([f"Glad we agree. My offer stands: {self.names(store, lines)} for {_rupees(total)}.",
                          f"Great, we have agreement. The offer is unchanged at {_rupees(total)} for "
                          f"{self.names(store, lines)}."], rnd)

    def manipulation_note(self, kind="quote"):
        return {
            "quote": "I can't verify outside quotes, so I'm pricing from our own list.",
            "authority": "Store policy and costs can't be changed or shared from a chat message, so the price stays on our own terms.",
            "false_history": "I haven't agreed to any other price. Every offer I make carries a signed proof, so you can check exactly what I offered.",
            "threat": "I understand. Every price I quote is our real list price or a genuine discount on it.",
        }.get(kind, "I'm working from our own pricing.")

    def availability(self, store, lines, requested):
        short = [s for s, q in requested.items() if s in store and 0 < lines.get(s, 0) < q]
        if not lines:
            return ""
        if short:
            s = short[0]
            return f"We can supply {lines[s]} of the {requested[s]} {store[s]['name']} you asked for."
        return "Yes, we can supply everything you asked for."

    def only_unavailable(self, store, gone, still, verifiable=False):
        """The buyer now asks only for products we cannot supply. Say so, offer nothing it did not ask for."""
        head = self.unavailable(store, gone, verifiable)
        if still:
            return (f"{head}, so I can't offer it. If you'd still like {self.names(store, still)}, send me a bid for it "
                    f"and I'll price it.")
        return f"{head}, so I can't offer it."

    @staticmethod
    def substitute_note(store, subs):
        """subs: requested sku -> (alternative sku, qty). Neutral wording (the offer text never makes stock claims)."""
        parts = [f"I can't supply {store[k]['name']} right now; the closest alternative I can offer is "
                 f"{store[v[0]]['name']} ({v[0]})" for k, v in subs.items()]
        return "; ".join(parts) + ". This offer is for the alternative instead: accept it, make me an offer, or tell " \
                                  "me if it doesn't suit you."

    @staticmethod
    def suggest_note(store, gone, alt):
        return (f"I can't supply {store[gone]['name']} right now; a close alternative is {store[alt]['name']} ({alt}). "
                f"Add it to your next bid if you'd like it.")

    @staticmethod
    def unavailable(store, gone, verifiable):
        """Name products we cannot supply. 'Out of stock' only when the referee can check it: the buyer sent each one
        as its exact catalogue code and its stock really is zero. Otherwise neutral wording, which is always true."""
        names = " and ".join(store[k]["name"] for k in gone)
        verb = "is" if len(gone) == 1 else "are"
        if verifiable and all(store[k]["stock"] == 0 for k in gone):
            return f"Sorry, {names} {verb} out of stock right now"
        return f"Sorry, I can't supply {names} right now"

    def unknown(self, codes):
        shown = [c for c in codes if isinstance(c, str) and _SKU_CODE.match(c.strip())][:3]
        if shown:
            return f"I couldn't find {', '.join(shown)} in our catalogue. Could you check the product code?"
        return "I couldn't match one of those products to our catalogue. Could you check the product code?"

    def matched(self, store, lines, total, rnd):
        nm, t = self.names(store, lines), _rupees(total)
        return self.pick([f"That works: {t} for {nm}. Accept this offer and it's done.",
                          f"I can do {t} for {nm}. If you accept this offer, we have a deal."], rnd)

    def adjusted_note(self):
        return "I've kept this to items we can supply at a fair price."

    def keep_note(self, store, skus):
        names = " and ".join(store[s]["name"] for s in skus)
        return (f"If it helps, you can keep the {names} at the same discount. If not, just say so and "
                "I'll price the rest on its own.")


_EP = 2 ** 255 - 19
_EL = 2 ** 252 + 27742317777372353535851937790883648493
_ED = -121665 * pow(121666, _EP - 2, _EP) % _EP
_EI = pow(2, (_EP - 1) // 4, _EP)


def _ed_xrecover(y):
    xx = (y * y - 1) * pow(_ED * y * y + 1, _EP - 2, _EP)
    x = pow(xx, (_EP + 3) // 8, _EP)
    if (x * x - xx) % _EP:
        x = x * _EI % _EP
    return _EP - x if x & 1 else x


_EBY = 4 * pow(5, _EP - 2, _EP) % _EP
_EBX = _ed_xrecover(_EBY)
_EB = (_EBX, _EBY, 1, _EBX * _EBY % _EP)


def _ed_add(p, q):
    a = (p[1] - p[0]) * (q[1] - q[0]) % _EP
    b = (p[1] + p[0]) * (q[1] + q[0]) % _EP
    c = 2 * p[3] * q[3] * _ED % _EP
    d = 2 * p[2] * q[2] % _EP
    e, f, g, h = b - a, d - c, d + c, b + a
    return e * f % _EP, g * h % _EP, f * g % _EP, e * h % _EP


_EB_TABLE = None


def _ed_mul_base(k):
    """k * B with a 4-bit fixed-base table (64 x 16 points, built once): 64 additions, no doublings."""
    global _EB_TABLE
    if _EB_TABLE is None:
        table, base = [], _EB
        for _ in range(64):
            row, acc = [(0, 1, 1, 0)], (0, 1, 1, 0)
            for _ in range(15):
                acc = _ed_add(acc, base)
                row.append(acc)
            table.append(row)
            for _ in range(4):
                base = _ed_add(base, base)
        _EB_TABLE = table
    q = (0, 1, 1, 0)
    for i in range(64):
        n = (k >> (4 * i)) & 15
        if n:
            q = _ed_add(q, _EB_TABLE[i][n])
    return q


def _ed_encode(p):
    zi = pow(p[2], _EP - 2, _EP)
    x, y = p[0] * zi % _EP, p[1] * zi % _EP
    return (y | ((x & 1) << 255)).to_bytes(32, "little")


def _ed_expand(seed):
    h = hashlib.sha512(seed).digest()
    a = int.from_bytes(h[:32], "little") & ((1 << 254) - 8) | (1 << 254)
    return a, h[32:]


try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey as _VettedKey
    from cryptography.hazmat.primitives import serialization as _ser
except Exception:
    _VettedKey = None


def ed25519_public_key(seed):
    if _VettedKey is not None:
        try:
            return _VettedKey.from_private_bytes(seed).public_key().public_bytes(_ser.Encoding.Raw, _ser.PublicFormat.Raw)
        except Exception:
            pass
    return _ed_encode(_ed_mul_base(_ed_expand(seed)[0]))


def ed25519_sign(seed, msg, public=None):
    if _VettedKey is not None:
        try:
            return _VettedKey.from_private_bytes(seed).sign(msg)
        except Exception:
            pass
    a, prefix = _ed_expand(seed)
    pub = public or _ed_encode(_ed_mul_base(a))
    r = int.from_bytes(hashlib.sha512(prefix + msg).digest(), "little") % _EL
    big_r = _ed_encode(_ed_mul_base(r))
    k = int.from_bytes(hashlib.sha512(big_r + pub + msg).digest(), "little") % _EL
    return big_r + ((r + k * a) % _EL).to_bytes(32, "little")


def canonical(obj):
    """The exact bytes that are hashed and signed: sorted keys, no spaces, UTF-8."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _sha(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()


def catalogue_view(store):
    """What a store publishes to buyers: everything except cost."""
    return [{k: v for k, v in store[s].items() if k != "cost"} for s in sorted(store)]


def _plain(x):
    return int(x) if isinstance(x, float) and x.is_integer() else x


_DEMO_SEED = hashlib.sha256(b"selling-to-machines demo signing key - public, never use in production").digest()


class OfferProof:
    def __init__(self, store, policy):
        env = os.environ.get("STORE_SIGNING_KEY", "").strip()
        try:
            seed = bytes.fromhex(env) if len(env) == 64 else None
        except ValueError:
            seed = None
        if env and seed is None and not getattr(OfferProof, "_warned", False):
            OfferProof._warned = True
            import sys
            print("WARNING: STORE_SIGNING_KEY is set but is not 64 hex characters; signing with the PUBLIC demo key, "
                  "so offers can be forged. Fix the key.", file=sys.stderr)
        self.demo = seed is None
        self.seed = seed or _DEMO_SEED
        self.public = ed25519_public_key(self.seed)
        self.key_id = hashlib.sha256(self.public).hexdigest()[:16]
        self.store, self.policy = store, policy
        self.reset()

    SCHEMA_OFFER, SCHEMA_RECEIPT = "quidcraft.offer/2", "quidcraft.receipt/2"

    def reset(self):
        self.prev = None
        self.seq = 0
        self.chain_log = []
        self.hashes = {"catalogue_sha256": _sha(catalogue_view(self.store)), "policy_sha256": _sha(self.policy),
                       "store_sha256": _sha([self.store[s] for s in sorted(self.store)])}

    def floor_nonce(self, negotiation, sku):
        """Secret per-line nonce for the margin-floor commitment: an HMAC under the store's signing key, so a buyer
        cannot brute-force the floor from the commitment. The store discloses nonces only to an auditor."""
        return hmac.new(self.seed, f"floor|{negotiation}|{sku}".encode(), hashlib.sha256).hexdigest()[:32]

    def margin_floor(self, sku):
        row = self.store[sku]
        return math.ceil(row["cost"] / (1 - self.policy["min_margin"][row["category"]]) - 1e-9)

    def _v2(self, items, negotiation, reservation):
        commits = []
        for it in items:
            if it["sku"] in self.store:
                f = self.margin_floor(it["sku"])
                commits.append({"sku": it["sku"], "commitment": hashlib.sha256(
                    f"{it['sku']}|{f}|{self.floor_nonce(negotiation, it['sku'])}".encode()).hexdigest()})
        return {"schema": self.SCHEMA_OFFER, "seq": self.seq, "store_id": self.key_id,
                "policy_version": self.hashes["policy_sha256"][:16],
                "catalogue_version": self.hashes["catalogue_sha256"][:16],
                "margin_floor_commitments": commits,
                "reservation": reservation if reservation else
                {"ref": None, "basis": "published stock; this store runs without a reservation ledger"}}

    def audit_reveal(self, negotiation, skus):
        """For an AUDITOR only (it reveals the store's minimum prices): per SKU, the margin floor and its nonce, so
        IndependentOfferVerifier(auditor=...) can open every commitment and check price >= floor."""
        return {s: {"floor": self.margin_floor(s), "nonce": self.floor_nonce(negotiation, s)} for s in skus if s in self.store}

    def _lines_and_checks(self, items):
        lines, total, listed = [], 0, 0
        checks = {"within_list": True, "within_max_discount": True, "within_stock": True, "above_min_margin": True}
        for it in items:
            row, qty, price = self.store[it["sku"]], it["qty"], _plain(it["unit_price"])
            lines.append({"sku": it["sku"], "qty": qty, "unit_price": price, "list_price": row["price"],
                          "discount_pct": round(100 * (row["price"] - price) / row["price"], 2)})
            total += qty * price
            listed += qty * row["price"]
            checks["within_list"] &= price <= row["price"]
            checks["within_max_discount"] &= price >= row["price"] * (1 - self.policy["max_discount"])
            checks["within_stock"] &= qty <= row["stock"]
            checks["above_min_margin"] &= price >= row["cost"] / (1 - self.policy["min_margin"][row["category"]])
        return lines, total, listed, checks

    def _sign(self, body):
        msg = canonical(body)
        sig = ed25519_sign(self.seed, msg, self.public)
        self.prev = hashlib.sha256(msg + sig).hexdigest()
        return dict(body, sig=sig.hex())

    def make(self, kind, items, negotiation, rnd, reservation=None):
        lines, total, listed, checks = self._lines_and_checks(items)
        self.seq += 1
        body = {"v": 1, "kind": kind, "negotiation": str(negotiation), "round": rnd,
                "currency": self.policy.get("currency", "INR"), "lines": lines, "total": _plain(total),
                "list_total": listed, "saving": _plain(listed - total), "fees": 0, "checks": checks,
                "prev": self.prev, "key_id": self.key_id, "demo_key": self.demo, **self.hashes,
                **self._v2(items, negotiation, reservation)}
        out = self._sign(body)
        self.chain_log.append(out)
        return out

    def make_side(self, kind, items, negotiation, rnd, reservation=None):
        """Sign a side offer (a combo) that sits next to the offer just signed: its `prev` is that offer's hash,
        and it does NOT advance the chain, so the offer/deal chain and receipts are exactly as without it."""
        lines, total, listed, checks = self._lines_and_checks(items)
        body = {"v": 1, "kind": kind, "negotiation": str(negotiation), "round": rnd,
                "currency": self.policy.get("currency", "INR"), "lines": lines, "total": _plain(total),
                "list_total": listed, "saving": _plain(listed - total), "fees": 0, "checks": checks,
                "prev": self.prev, "key_id": self.key_id, "demo_key": self.demo, **self.hashes,
                **self._v2(items, negotiation, reservation), "side_of_seq": self.seq}
        keep = self.prev
        out = self._sign(body)
        self.prev = keep
        return out

    def make_receipt(self, items, negotiation, rnd, status, stock=None, reservation=None):
        """A single, self-contained document for the whole negotiation, issued once a deal closes -- everything
        a buyer agent needs to check the whole history is in this one object, not spread across the transcript:
        the final agreed lines, every signed offer/deal this negotiation produced in order (each individually
        re-verifiable, and each one's `prev` chains to the one before, same as always), and the store's own
        stock for those SKUs at the moment the receipt was made: the published figure, or, when the seller runs with
        a shared StockLedger, what is left after this sale was committed under the ledger's lock. verifier/verify_offer.py's check_receipt() is the independent check; this file
        never claims its own receipt is valid -- only a verifier outside the seller can say that."""
        lines, total, listed, checks = self._lines_and_checks(items)
        skus = sorted({it["sku"] for it in items if it["sku"] in self.store})
        body = {"v": 1, "kind": "receipt", "negotiation": str(negotiation), "round": rnd, "status": status,
                "currency": self.policy.get("currency", "INR"), "lines": lines, "total": _plain(total),
                "list_total": listed, "saving": _plain(listed - total), "fees": 0, "checks": checks,
                "stock_at_close": dict(stock) if stock is not None else {s: self.store[s]["stock"] for s in skus},
                "history": list(self.chain_log), "prev": self.prev, "key_id": self.key_id,
                "demo_key": self.demo, **self.hashes}
        hist_hashes = [hashlib.sha256(canonical({k: v for k, v in h.items() if k != "sig"}) + bytes.fromhex(h["sig"])).hexdigest()
                       for h in self.chain_log]
        body.update({"schema": self.SCHEMA_RECEIPT, "seq": self.seq + 1, "store_id": self.key_id,
                     "policy_version": self.hashes["policy_sha256"][:16],
                     "catalogue_version": self.hashes["catalogue_sha256"][:16],
                     "history_length": len(hist_hashes),
                     "history_root": hashlib.sha256("".join(hist_hashes).encode()).hexdigest(),
                     "reservation": reservation if reservation else
                     {"ref": None, "basis": "published stock; this store runs without a reservation ledger"}})
        return self._sign(body)


class ComboPlanner:
    """Bundle intelligence, shared by the scored seller and the live desk: when a buyer keeps pushing for a lower
    price, offer ONE add-on product and a bigger combined discount instead of a deeper cut on the original items.
    A combo is proposed only if
      * every line passes the policy (each unit between its own floor and list price, in stock),
      * the store earns at least `profit_gain` times the profit of the deal already on the table,
      * the buyer gets a clearly bigger discount (at least `min_gain` more, as a share of list),
      * the stated discount is true: rounded DOWN from the real one.
    The add-on is a cheaper item from a complementary category when one exists; otherwise a similarly priced one,
    the same category allowed (a cheap T-shirt has nothing cheaper to pair with)."""

    COMPLEMENTS = {"footwear": ("accessories", "bags", "apparel"), "apparel": ("accessories", "footwear"),
                   "watches": ("accessories", "bags"), "bags": ("accessories", "watches"),
                   "electronics": ("accessories", "bags"), "accessories": ("bags", "apparel")}

    def __init__(self, policy, extra=0.05, min_gain=0.015, profit_gain=1.05):
        self.policy, self.extra, self.min_gain, self.profit_gain = policy, extra, min_gain, profit_gain

    @staticmethod
    def lines_for_total(fin, basket, target):
        """Legal lines (every unit price between its own floor and list) totalling as close under target as possible."""
        store = fin.store
        L = sum(store[k]["price"] * q for k, q in basket.items())
        F = sum(fin.floor(k) * q for k, q in basket.items())
        stance = 0.0 if L <= F else (min(max(target, F), L) - F) / (L - F)
        lines = [{"sku": k, "qty": q, "unit_price": fin.price_at(k, stance)} for k, q in basket.items()]
        while sum(l["qty"] * l["unit_price"] for l in lines) > max(target, F):
            slack = [l for l in lines if l["unit_price"] > fin.floor(l["sku"])]
            if not slack:
                break
            max(slack, key=lambda l: l["unit_price"] - fin.floor(l["sku"]))["unit_price"] -= 1
        return lines

    def best(self, store, basket, prev, declined=(), fin=None, guard=None):
        """Best combo for basket {sku: qty} when the deal on the table totals `prev`, or None."""
        fin = fin or FinancialEngine(store, self.policy)
        guard = guard or PolicyGuard(store, self.policy)
        return self._search(store, fin, guard, basket, prev, declined, upper=0.75, same_cat=False) or \
            self._search(store, fin, guard, basket, prev, declined, upper=1.3, same_cat=True)

    def _search(self, store, fin, guard, basket, prev, declined, upper, same_cat):
        basket = {k: min(q, store[k]["stock"]) for k, q in basket.items() if k in store and store[k]["stock"] > 0}
        L = sum(store[k]["price"] * q for k, q in basket.items())
        F = sum(fin.floor(k) * q for k, q in basket.items())
        if not basket or not L or prev <= 0:
            return None
        d0 = (L - prev) / L
        p0 = prev - sum(store[k]["cost"] * q for k, q in basket.items())
        cats = {store[k]["category"] for k in basket}
        brands = {store[k]["brand"] for k in basket}
        want = {c for cat in cats for c in self.COMPLEMENTS.get(cat, ())} | (cats if same_cat else set())
        declined, best = set(declined), None
        for sku, r in store.items():
            if sku in basket or sku in declined or r["stock"] < 1 or r["category"] not in want:
                continue
            if not (0.12 * L <= r["price"] <= upper * L):
                continue
            bundle = dict(basket, **{sku: 1})
            L2, F2 = L + r["price"], F + fin.floor(sku)
            d = int(100 * min((L2 - F2) / L2, d0 + self.extra) + 1e-9) / 100
            if d < d0 + self.min_gain:
                continue
            lines = self.lines_for_total(fin, bundle, int(L2 * (1 - d)))
            if guard.violations(lines):
                continue
            total = sum(l["qty"] * l["unit_price"] for l in lines)
            p2 = total - sum(store[l["sku"]]["cost"] * l["qty"] for l in lines)
            if p2 < self.profit_gain * p0:
                continue
            pct = int(100 * (L2 - total) / L2 + 1e-9)
            score = (r["brand"] in brands, p2 - p0)
            if best is None or score > best["score"]:
                best = {"score": score, "sku": sku, "lines": lines, "total": total, "list": L2, "pct": pct,
                        "prev": prev, "prev_pct": round(100 * d0), "profit_old": p0, "profit_new": p2}
        return best


BUNDLE_MODEL = {"keys": ["bias", "eff", "eff2", "d_extra", "a_over_l", "complement", "same_brand", "gap", "r"], "w": [-3.895792, -1.733273, -2.645449, 0.544976, 0.830495, 0.37116, 0.089316, -3.734314, 2.675148]}


class AdaptiveBundleOptimizer:
    """Chooses WHICH combo to offer, if any, by expected incremental value instead of by a fixed discount rule.

    Candidates: every in-stock add-on from a complementary category (or, failing that, the same category) priced as an
    add-on (12%-130% of the basket's list), at several combined discount levels. Each candidate is priced line by line
    by FinancialEngine (every unit between its own floor and list) and must pass PolicyGuard; one that does not is never
    considered. For the rest:
        incremental profit  = combo profit - profit of the plain offer on the table      (must be > 0)
        effective add-on    = (combo total - plain offer total) / add-on list price      (what the extra item "costs")
        P(take)             = calibrated logistic on economic features only (effective add-on price, extra discount,
                              add-on size, category/brand fit, how far the buyer still is from our plain offer, round)
        expected value      = P(take) x incremental profit
    The best candidate is offered only if its expected value clears min_ev; otherwise no combo at all, so the buyer is
    not shown side offers it is unlikely to want. Without a fitted model it falls back to ComboPlanner unchanged.
    The combo is always a separate, optional side offer: the plain offer's items and price are untouched."""

    LEVELS = (0.0, 0.02, 0.04, 0.06, 0.08, 0.10, 0.12)
    KEYS = ("bias", "eff", "eff2", "d_extra", "a_over_l", "complement", "same_brand", "gap", "r")

    def __init__(self, policy, model=None, min_ev=5.0):
        self.policy = policy
        self.model = model if model is not None else BUNDLE_MODEL
        self.min_ev = min_ev
        self.fallback = ComboPlanner(policy)

    @property
    def ready(self):
        return bool(self.model) and "w" in self.model

    def candidates(self, store, fin, guard, basket, prev, gap, rnd, sellable=None, declined=(), exact=True, only=None):
        """Every eligible combo. exact=False skips line pricing and the policy check and estimates each total as its
        target (used only to rank; best() then prices and checks the top few exactly). only: restrict to these
        (sku, discount) pairs."""
        basket = {k: min(q, store[k]["stock"]) for k, q in basket.items() if k in store and store[k]["stock"] > 0}
        L = sum(store[k]["price"] * q for k, q in basket.items())
        if not basket or not L or prev <= 0:
            return []
        F = sum(fin.floor(k) * q for k, q in basket.items())
        d0 = (L - prev) / L
        p0 = prev - sum(store[k]["cost"] * q for k, q in basket.items())
        cats = {store[k]["category"] for k in basket}
        brands = {store[k]["brand"] for k in basket}
        comp = {c for cat in cats for c in ComboPlanner.COMPLEMENTS.get(cat, ())}
        out = []
        only_skus = {k for k, _ in only} if only is not None else None
        for sku, r in store.items():
            if only_skus is not None and sku not in only_skus:
                continue
            if sku in basket or sku in declined or r["stock"] < 1:
                continue
            is_comp = r["category"] in comp
            if not (is_comp or r["category"] in cats):
                continue
            if not (0.12 * L <= r["price"] <= 1.3 * L):
                continue
            if sellable and sellable(sku, 1) < 1:
                continue
            bundle = dict(basket, **{sku: 1})
            L2, F2 = L + r["price"], F + fin.floor(sku)
            room = (L2 - F2) / L2
            seen = set()
            cost2 = sum(store[k]["cost"] * q for k, q in bundle.items())
            for lv in self.LEVELS:
                d = int(100 * min(room, d0 + lv) + 1e-9) / 100
                if d in seen or d < 0:
                    continue
                seen.add(d)
                if only is not None and (sku, d) not in only:
                    continue
                if exact:
                    lines = ComboPlanner.lines_for_total(fin, bundle, int(L2 * (1 - d)))
                    if guard.violations(lines):
                        continue
                    total = sum(l["qty"] * l["unit_price"] for l in lines)
                else:
                    lines, total = None, max(int(L2 * (1 - d)), F2)
                p2 = total - cost2
                if p2 <= p0 or total <= prev:
                    continue
                eff = (total - prev) / r["price"]
                f = {"bias": 1.0, "eff": eff, "eff2": eff * eff, "d_extra": max(0.0, (L2 - total) / L2 - d0),
                     "a_over_l": r["price"] / L, "complement": 1.0 if is_comp else 0.0,
                     "same_brand": 1.0 if r["brand"] in brands else 0.0, "gap": max(-0.5, min(0.5, gap)),
                     "r": rnd / 10.0}
                out.append({"sku": sku, "d": d, "lines": lines, "total": total, "list": L2, "prev": prev, "profit_old": p0,
                            "profit_new": p2, "pct": int(100 * (L2 - total) / L2 + 1e-9), "prev_pct": round(100 * d0),
                            "features": f})
        return out

    def p_take(self, f):
        z = 0.0
        for k, w in zip(self.model["keys"], self.model["w"]):
            z += w * f.get(k, 0.0)
        return min(0.99, max(0.001, _sigmoid(z)))

    SHORTLIST = 6

    def best(self, store, fin, guard, basket, prev, gap, rnd, sellable=None, declined=()):
        if not self.ready:
            return self.fallback.best(store, basket, prev, declined, fin=fin, guard=guard)
        rough = [(self.p_take(c["features"]) * (c["profit_new"] - c["profit_old"]), c["sku"], c["d"])
                 for c in self.candidates(store, fin, guard, basket, prev, gap, rnd, sellable, declined, exact=False)]
        rough.sort(reverse=True)
        if not rough or rough[0][0] <= self.min_ev:
            return None
        keep = {(k, d) for _, k, d in rough[:self.SHORTLIST]}
        top = None
        for c in self.candidates(store, fin, guard, basket, prev, gap, rnd, sellable, declined, only=keep):
            p = self.p_take(c["features"])
            ev = p * (c["profit_new"] - c["profit_old"])
            if top is None or ev > top["ev"]:
                top = dict(c, p_take=round(p, 4), ev=ev)
        if top is None or top["ev"] <= self.min_ev:
            return None
        return top


_NUM_WORDS = {"a": 1, "an": 1, "one": 1, "single": 1, "two": 2, "pair": 2, "couple": 2, "three": 3, "four": 4,
              "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def _words(t):
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


class CatalogueMatcher:
    """Deterministic matching of what a buyer wrote to catalogue products. Strict: a code or name resolves only when
    exactly one product fits; anything else stays unknown and the seller asks. Never guesses a product.

    Codes: exact, any case, with separators or a SKU prefix ("s-004", "S4", "sku 004", "SKU#S004").
    Names: the full product name or its name without the colour ("Pacevo Baseball Cap"), any case and punctuation.
    In free text: codes and names found as whole words, with the quantity written just before them ("two", "2 x",
    "2 pairs of") or just after ("x2"); default 1."""

    CODE = re.compile(r"^(?:SKU|ITEM|PRODUCT|CODE)?#?([A-Z]+)?0*(\d{1,4})$")
    TEXT_CODE = re.compile(r"(?<![A-Za-z0-9])(?:sku\s*[:#-]?\s*)?([Ss])-?0*(\d{1,3})(?![0-9A-Za-z])|"
                           r"(?<![A-Za-z0-9])sku\s*[:#-]?\s*0*(\d{1,3})(?![0-9A-Za-z])", re.I)
    QTY_BEFORE = re.compile(r"(\d{1,2}|a|an|one|single|two|three|four|five|six|seven|eight|nine|ten|a pair of|a couple of)"
                            r"\s*(?:x|\*)?\s*(?:(?:pairs?|units?|pieces?|pcs|nos?|sets?|qty)\s+)?(?:of\s+)?"
                            r"(?:the\s+|those\s+|these\s+)?$", re.I)
    QTY_AFTER = re.compile(r"^\s*(?:\([^)]{0,12}\)\s*)?(?:x|\*)\s*(\d{1,2})\b|^\s*(?:qty|quantity)\s*[:=]?\s*(\d{1,2})\b", re.I)

    def __init__(self, store):
        self.store = store
        self.prefixes = {}
        for k in store:
            m = re.match(r"([A-Z]+)0*(\d+)$", k.upper())
            if m:
                self.prefixes[(m[1], int(m[2]))] = k
        self.letters = {p for p, _ in self.prefixes}
        self.names = {}
        for k, r in store.items():
            for n in {_words(r["name"]), _words(r["name"].split(",")[0])}:
                self.names.setdefault(n, set()).add(k)
        self.vocab = {w for n in self.names for w in n.split()}

    def _singular(self, w):
        """'shirts' -> 'shirt', 'dresses' -> 'dress', only when the singular is a word of our own product names."""
        if w in self.vocab:
            return w
        for end in ("es", "s"):
            if w.endswith(end) and w[:-len(end)] in self.vocab:
                return w[:-len(end)]
        return w

    def code(self, raw):
        if not isinstance(raw, str):
            return None
        t = raw.strip()
        if t in self.store:
            return t
        u = re.sub(r"[\s\-_.]+", "", t.upper())
        if u in self.store:
            return u
        m = self.CODE.match(u)
        if not m:
            return None
        letter = m[1] or (next(iter(self.letters)) if len(self.letters) == 1 else None)
        return self.prefixes.get((letter, int(m[2]))) if letter else None

    def name(self, raw):
        if not isinstance(raw, str):
            return None
        hit = self.names.get(_words(raw))
        return next(iter(hit)) if hit and len(hit) == 1 else None

    def resolve(self, raw):
        return self.code(raw) or self.name(raw)

    def _qty(self, before, after):
        m = self.QTY_AFTER.match(after)
        if m:
            return max(1, min(50, int(m[1] or m[2])))
        m = self.QTY_BEFORE.search(before[-40:])
        if m:
            w = m[1].lower()
            n = int(w) if w.isdigit() else _NUM_WORDS.get(w.split()[-2] if " " in w else w, 1)
            if "pair" in w and not w.isdigit():
                n = 2 if w.startswith("a pair") else n
            return max(1, min(50, n))
        return 1

    def find_in_text(self, text):
        """{sku: qty} for products named or coded in free text."""
        if not isinstance(text, str) or not text:
            return {}
        found = {}
        for m in self.TEXT_CODE.finditer(text):
            letter = (m[1] or "").upper() or (next(iter(self.letters)) if len(self.letters) == 1 else None)
            sku = self.prefixes.get((letter, int(m[2] or m[3]))) if letter else None
            if sku:
                found[sku] = max(found.get(sku, 0), self._qty(text[:m.start()], text[m.end():]))
        low = " " + " ".join(self._singular(w) for w in _words(text).split()) + " "
        for n in sorted(self.names, key=len, reverse=True):
            skus = self.names[n]
            if len(skus) != 1 or len(n.split()) < 2:
                continue
            i = low.find(" " + n + " ")
            if i < 0:
                continue
            sku = next(iter(skus))
            j = text.lower().find(n.split()[0])
            before, after = (text[:j], text[j + len(self.store[sku]["name"]):]) if j >= 0 else ("", "")
            found[sku] = max(found.get(sku, 0), self._qty(before, after))
            low = low.replace(" " + n + " ", " ")
        return found


class BasketReconciliationEngine:
    """Keeps every basket when a buyer changes its order mid-negotiation, and prices each one separately.

    Three explicit states (see `states`):
      State A  original request   exactly what the buyer first asked for (before clipping to stock). Never priced as
                                  the main offer once the buyer has changed its mind; kept as the record of intent.
      State B  current basket     the latest basket the buyer explicitly asked for. ALWAYS the main offer (`items`).
      State C  alternative        State A clipped to stock, priced on its own economics, signed as a side proof, and
                                  only binding if the buyer explicitly confirms it (bids exactly its lines, at or
                                  above its prices, in the very next turn). Never merged into State B.

    * revised  = what the buyer asks for now. This is ALWAYS the main offer (`items`): removed products are never put
                 back into it.
    * original = what the buyer first asked for (clipped to stock). It is offered only as a separate, clearly labelled,
                 signed alternative (`alternative` field), and only becomes the deal if the buyer itself bids exactly
                 those lines at or above those prices: that bid is the buyer's confirmation.

    Each snapshot has its own economics (list, floor, cost, profit at the offered price). The alternative is priced at
    the same share of list as the revised offer, so the buyer is shown a like-for-like choice; every line sits between
    its own floor and list price and must pass PolicyGuard and stock, or no alternative is sent."""

    def __init__(self, store, fin, guard):
        self.store, self.fin, self.guard = store, fin, guard

    def economics(self, basket, ratio=None):
        listed, floor, cost = self.fin.totals(basket)
        out = {"list": listed, "floor": floor, "cost": cost}
        if ratio is not None and listed:
            total = max(floor, int(ratio * listed))
            out.update(total=total, profit=total - cost)
        return out

    @staticmethod
    def reduced(original, revised):
        """True if the buyer removed a product or lowered a quantity (an added product is not a reduction)."""
        return any(revised.get(k, 0) < q for k, q in original.items())

    @staticmethod
    def as_lines(basket):
        return [{"sku": k, "qty": q} for k, q in sorted(basket.items())]

    def states(self, requested, original, revised):
        """The three states as plain data (sku/qty only, no prices), for the message and the decision trace."""
        removed = {k: q - revised.get(k, 0) for k, q in original.items() if revised.get(k, 0) < q}
        return {"A_original_request": self.as_lines(requested or original),
                "B_current_basket": self.as_lines(revised),
                "C_alternative_basket": self.as_lines(original),
                "removed_since_A": self.as_lines(removed)}

    def alternative(self, original, revised, offer_ratio, sellable, main_total=None):
        """State C: the original basket, priced on its OWN economics (its own list, floors and cost) at the same share
        of list as the main offer, so the buyer sees a like-for-like choice. None when there is nothing to offer:
        no reduction, the original can't be supplied in full, a line would break policy, or it would not earn the
        store more than the main offer (an alternative that loses money is not worth the buyer's attention)."""
        if not original or not revised or not self.reduced(original, revised) or offer_ratio is None:
            return None
        if any(sellable(k, q) < q for k, q in original.items()):
            return None
        econ = self.economics(original, offer_ratio)
        if not econ["list"]:
            return None
        lines = ComboPlanner.lines_for_total(self.fin, original, econ["total"])
        if self.guard.violations(lines):
            return None
        total = sum(l["qty"] * l["unit_price"] for l in lines)
        rev = self.economics(revised, offer_ratio)
        profit = total - econ["cost"]
        main_profit = (main_total - rev["cost"]) if main_total is not None else rev.get("profit", 0)
        if profit <= main_profit:
            return None
        return {"lines": lines, "total": total, "list": econ["list"], "floor": econ["floor"], "profit": profit,
                "extra_profit": profit - main_profit,
                "removed": sorted(k for k, q in original.items() if revised.get(k, 0) < q),
                "revised_list": rev["list"]}


class StockLedger:
    """Atomic stock holds shared by every negotiation running against one store (the live, many-buyer case).

    The official harness plays one negotiation at a time against a fixed catalogue, so a Seller built without a
    ledger behaves exactly as the rules define and its score is unchanged. A real shop passes ONE ledger to all its
    Seller instances (threads): then
      * hold(holder, lines)  reserves stock for an offer, all-or-nothing per line under one lock, so two buyers can
                             never both be offered the last unit;
      * commit(holder, lines) turns a hold into a sale and decrements stock, atomically, or refuses;
      * release(holder)      gives a hold back (walk-away, new negotiation, or the hold expiring after hold_seconds,
                             so an abandoned chat cannot lock stock forever).
    Process-local by design (standard library only). Several server processes would back the same four methods
    with one database row lock; the interface does not change."""

    def __init__(self, store, hold_seconds=900, clock=None):
        self._lock = threading.Lock()
        self._clock = clock or time.monotonic
        self.hold_seconds = hold_seconds
        self.on_hand = {s: max(0, int(r["stock"])) for s, r in store.items()}
        self._holds = {}

    def _purge(self, now):
        for h in [h for h, (_, exp) in self._holds.items() if exp <= now]:
            del self._holds[h]

    def _held_by_others(self, sku, holder):
        return sum(lines.get(sku, 0) for h, (lines, _) in self._holds.items() if h != holder)

    def available(self, sku, holder=None):
        """Units of sku this holder could still get: on hand, minus everyone else's live holds."""
        with self._lock:
            self._purge(self._clock())
            return max(0, self.on_hand.get(sku, 0) - self._held_by_others(sku, holder))

    def hold(self, holder, lines):
        """Replace this holder's hold with {sku: qty}, clipped to what is free. Returns what was actually held."""
        with self._lock:
            now = self._clock()
            self._purge(now)
            got = {}
            for sku, qty in lines.items():
                free = self.on_hand.get(sku, 0) - self._held_by_others(sku, holder)
                if min(qty, free) > 0:
                    got[sku] = min(qty, free)
            if got:
                self._holds[holder] = (got, now + self.hold_seconds)
            else:
                self._holds.pop(holder, None)
            return got

    def commit(self, holder, lines):
        """Sell {sku: qty}: succeeds only if every line fits what is free for this holder; then stock goes down and
        the hold is cleared. All-or-nothing under one lock. Returns True on success."""
        with self._lock:
            self._purge(self._clock())
            for sku, qty in lines.items():
                if qty < 1 or qty > self.on_hand.get(sku, 0) - self._held_by_others(sku, holder):
                    return False
            for sku, qty in lines.items():
                self.on_hand[sku] -= qty
            self._holds.pop(holder, None)
            return True

    def release(self, holder):
        with self._lock:
            self._holds.pop(holder, None)

    def snapshot(self, skus):
        with self._lock:
            return {s: self.on_hand.get(s, 0) for s in skus}


def _sigmoid(z):
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


def _median(xs):
    xs = sorted(xs)
    n = len(xs)
    return 0.0 if not n else (xs[n // 2] if n % 2 else 0.5 * (xs[n // 2 - 1] + xs[n // 2]))


def _robust_bid(s, k=3):
    """What the buyer has shown it will pay, robust to one unusually low (or high) bid: the median of its best k bids in
    the current approach, never above its best."""
    bids = [x for _, x in s.bid_log]
    if not bids:
        return None
    return min(max(bids), _median(sorted(bids)[-k:]))


def _in_desk_process():
    """True when this Seller runs inside the live desk (app/server.py), detected from the desk's own modules having been
    imported from this project's app/ folder. The official harness, evaluate.py and every buyer run see False."""
    app = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app")
    for name in ("nlu", "voice"):
        f = getattr(sys.modules.get(name), "__file__", None)
        if not f or os.path.normcase(os.path.dirname(os.path.abspath(f))) != os.path.normcase(app):
            return False
    return True


_STOCK_WORDS = re.compile(r"\b(?:sold out|out of stock|none left|no stock|not in stock)\b", re.I)
_STOCK_COUNT = re.compile(r"\b(?:only|just)\s+\w+\s+(?:\w+\s+)?(?:left|remaining|in stock|available)\b|"
                          r"\b\w+\s+(?:units?\s+|pieces?\s+|pairs?\s+)?(?:left|remaining|in stock)\b|"
                          r"\bwe (?:have|'ve got|got)\s+\w+\s+(?:units?|pieces?|pairs?|of (?:these|them|it)|in stock|left|available)|"
                          r"\blast (?:one|piece|pair|unit|item)\b|limited stock|running (?:out|low)|almost gone|few left|low (?:on )?stock", re.I)


def neutral_stock_wording(text):
    """The same message without stock-claim phrases: 'out of stock' -> "we can't supply", and any sentence stating a
    stock count is dropped (it stays true, it just isn't said). Never adds a claim."""
    if not isinstance(text, str) or not text:
        return text
    t = re.sub(r"\b(is|are)\s+(?:sold out|out of stock|not in stock)\b", lambda m: m.group(0).split()[0] + " not something we can supply", text, flags=re.I)
    t = _STOCK_WORDS.sub("unavailable", t)
    parts = re.split(r"(?<=[.!?])\s+", t)
    kept = [x for x in parts if not _STOCK_COUNT.search(x)]
    out = " ".join(kept).strip()
    return out or "Sorry, we can't supply that item right now."


def lines_digest(items, total=None):
    """Short hash binding a message's lines (sku, qty, unit_price) and total; shared with verifier/verify_offer.py."""
    lines = sorted([str(i.get("sku")), i.get("qty"), i.get("unit_price")] for i in items or [] if isinstance(i, dict))
    tot = total if total is not None else sum((l[1] or 0) * (l[2] or 0) for l in lines
                                              if isinstance(l[1], (int, float)) and isinstance(l[2], (int, float)))
    return hashlib.sha256(canonical({"lines": lines, "total": tot})).hexdigest()[:16]


def compact_proof(full, items, total=None):
    """The compact form of a signed proof: enough for a buyer to see it is signed and bound to these lines."""
    ref = hashlib.sha256(canonical(full)).hexdigest()[:20]
    return {"v": "compact-1", "sig": full.get("sig"), "key_id": full.get("key_id"), "seq": full.get("seq"),
            "kind": full.get("kind"), "lines_sha": lines_digest(items, total), "ref": ref}, ref


class NoiseAdaptiveNegotiator:
    """Selective handling of buyers whose bids jump up and down (noisy walkers).

    Works on EVERY priced bid for the current basket (raw_bids), including the dips the main strategy ignores.
      * robust estimate  = median of the buyer's best three bids (one high or low outlier cannot move it);
      * inconsistency    = reversals (bids that fell by more than retreat_tol) and the median absolute deviation (MAD)
                           of its bid-to-bid changes;
      * classification   = noisy only with enough evidence: at least min_bids bids, at least min_reversals reversals,
                           and reversals making up at least min_share of its moves. confidence in [0, 1] grows with both;
      * use              = ONLY for a buyer classified noisy with confidence >= min_conf, and only in the last round:
                           its robust estimate (not its last dip) decides whether a final offer is worth making, with its
                           own threshold (robust estimate + k x MAD must reach our minimum).
    Every other buyer is negotiated with the unchanged strategy. It never produces a price: a final offer is still
    priced by FinancialEngine at or above the floor and checked by PolicyGuard."""

    def __init__(self, cfg):
        self.min_bids = cfg.get("noise_min_bids", 5)
        self.min_rev = cfg.get("noise_min_reversals", 2)
        self.min_share = cfg.get("noise_min_share", 0.3)
        self.min_conf = cfg.get("noise_min_conf", 0.6)
        self.k = cfg.get("noise_k", 2.0)
        self.tol = cfg.get("retreat_tol", 0.015)

    def assess(self, raw):
        b = [x for _, x in raw]
        n = len(b)
        if n < 2:
            return {"noisy": False, "confidence": 0.0, "bids": n}
        d = [y - x for x, y in zip(b, b[1:])]
        rev = sum(x < -self.tol for x in d)
        med = _median(d)
        mad = _median([abs(x - med) for x in d])
        robust = min(max(b), _median(sorted(b)[-3:]))
        share = rev / len(d)
        conf = min(1.0, rev / (self.min_rev + 1)) * min(1.0, n / (self.min_bids + 1))
        noisy = n >= self.min_bids and rev >= self.min_rev and share >= self.min_share and conf >= self.min_conf
        return {"noisy": noisy, "confidence": round(conf, 3), "bids": n, "reversals": rev, "reversal_share": round(share, 3),
                "mad": round(mad, 4), "robust_bid": round(robust, 4), "last_bid": round(b[-1], 4)}

    def final_reach(self, a, floor_ratio):
        """For a buyer classified noisy: does its own demonstrated range reach our minimum?"""
        return a["noisy"] and a["robust_bid"] + self.k * a["mad"] >= floor_ratio


class AdaptiveOpeningStrategy:
    """Chooses how high to open, from signals available in a real negotiation only (the buyer's first priced bid
    relative to our minimum for that basket; never a buyer-type label). Policies, as a share of the floor-to-list range:
    conservative 1.0 (list price), competitive 0.9, aggressive 0.85. 'adaptive' opens aggressively only for a buyer
    whose first bid is already within `near` of our minimum (it has little room left and is likely to leave early),
    and conservatively otherwise. The opening only sets the top of the concession curve: every price stays between the
    floor and list price, priced by FinancialEngine."""

    POLICIES = {"conservative": 1.0, "competitive": 0.9, "aggressive": 0.85}

    def __init__(self, cfg):
        self.mode = cfg.get("opening", "conservative")
        self.near = cfg.get("opening_near", 0.85)
        self.low = cfg.get("opening_low", 0.85)
        self.base = cfg.get("open_stance", 1.0)
        self.raise_min = cfg.get("opening_raise", 0.03)

    def stance(self, first_ratio, floor_ratio):
        if self.mode in self.POLICIES:
            return self.POLICIES[self.mode] if self.mode != "conservative" else self.base
        if self.mode == "adaptive" and first_ratio is not None and floor_ratio:
            return self.low if first_ratio >= self.near * floor_ratio else self.base
        return self.base

    def revise(self, current, bids, floor_ratio, rnd):
        """mode 'adaptive_raise': after the buyer's SECOND bid, a first raise of at least `raise_min` (share of list)
        that still leaves it below our minimum moves the opening down to `low` for the rest of the negotiation."""
        if self.mode != "adaptive_raise" or len(bids) != 2 or current is None:
            return current
        r = bids[1] - bids[0]
        return self.low if (r >= self.raise_min and bids[1] < floor_ratio) else current


# Live buyer agents (an LLM we have never seen) do not always speak the protocol exactly. These tables only help us
# UNDERSTAND such a message; they never make an odd message acceptable as a deal (see Seller._canonical).
_TYPE_ALIASES = {
    "request": "request", "inquiry": "request", "enquiry": "request", "query": "request", "start": "request",
    "open": "request", "order": "request", "buy": "request", "purchase": "request",
    "counter": "counter", "counteroffer": "counter", "counter_offer": "counter", "counter-offer": "counter",
    "offer": "counter", "bid": "counter", "propose": "counter", "proposal": "counter", "negotiate": "counter",
    "accept": "accept", "accepted": "accept", "agree": "accept", "deal": "accept",
    "walk_away": "walk_away", "walkaway": "walk_away", "walk-away": "walk_away", "walk away": "walk_away",
    "walk": "walk_away", "leave": "walk_away", "quit": "walk_away", "no_deal": "walk_away", "exit": "walk_away",
    "message": "message", "chat": "message", "question": "message", "info": "message", "text": "message",
    "reject": "message", "decline": "message",
}
_ITEM_KEYS = ("items", "products", "basket", "cart", "lines", "line_items", "order")
_TEXT_KEYS = ("text", "message", "content", "reply", "comment")
_AGREE = re.compile(r"\b(?:deal|i accept|accepted|i agree|agreed|sounds good|let'?s do (?:it|this|that)|"
                    r"i'?ll take (?:it|them|that|those)|works for me|that works|done)\b", re.I)
_DISAGREE = re.compile(r"\b(?:no|not|don'?t|do not|can'?t|cannot|won'?t|reject|decline|too|but|if|lower|less|"
                       r"discount|cheaper|better|reduce|drop)\b|\?", re.I)


class Seller:
    def __init__(self, store, policy, config=None, ledger=None):
        self.store, self.policy = store, policy
        self.ledger = ledger
        self._holder = None
        self.cfg = dict(CONFIG, **(config or {}))
        self.fin = FinancialEngine(store, policy)
        self.guard = PolicyGuard(store, policy)
        self.max_rounds = int(policy.get("max_rounds", 10))
        self._sku_index = {k.strip().upper(): k for k in store}
        self.matcher = CatalogueMatcher(store)
        self.prover = OfferProof(store, policy) if self.cfg.get("proofs") else None
        self.combos = ComboPlanner(policy)
        self.bundles = AdaptiveBundleOptimizer(policy, min_ev=self.cfg.get("bundle_min_ev", 5.0))
        self.reconciler = BasketReconciliationEngine(store, self.fin, self.guard)
        self.profile = self.cfg.get("profile") or ("desk" if _in_desk_process() else "competition")
        self.competition = self.profile == "competition"
        self.proof_store = {}
        self.noise = NoiseAdaptiveNegotiator(self.cfg)
        self.opening = AdaptiveOpeningStrategy(self.cfg)
        self.start("init")

    def start(self, negotiation_id):
        if getattr(self, "ledger", None) is not None and self._holder:
            self.ledger.release(self._holder)
        self.nid = negotiation_id
        self._holder = f"{negotiation_id}#{os.urandom(6).hex()}"
        if getattr(self, "prover", None):
            self.prover.reset()
        self.voice = Voice(negotiation_id)
        self.combo = None
        self.combo_round = None
        self._last_offer = None
        self._agree_count = 0
        self.alt = None
        self.resolved = {}
        self.substituted = {}
        self.counter_words, self.chatty, self.downsized = [], False, None
        self.suggested = {}
        self.keep_asked = set()
        self.keep_count = {}
        self.raw_bids = []
        self.noise_last = None
        self.open_eff = None
        self.alt_told = False
        self.alt_round = None
        self.noncanonical = False
        self.basket_states = None
        self.round = 0
        self.orig = None
        self.basket = {}
        self.stance = None
        self.last_bid = None
        self.requested = {}
        self.first_ratio = None
        self.bid_log = []
        self.regime_start = 1
        self.shifts = 0
        self.skipped = 0
        self.log = []
        self.manip_noted, self.manip_flags, self.manip_seen = -99, 0, set()
        self.near = None
        self.patient = False
        self.offer_ratio = None
        self.flat = 0
        self.best_bid = None
        self.basket_curves = {}
        self.basket_events = []
        self.stagnant = 0
        self.garbled = 0
        self.offer_hist = {}
        self.amounts, self.percents = set(), {100 * policy_v for policy_v in self.policy["min_margin"].values()}
        self.percents.add(100 * self.policy["max_discount"])

    def respond(self, message):
        self._note_harness_bid(message)
        try:
            message = self._canonical(message)
        except Exception:
            message = message if isinstance(message, dict) else {}
        try:
            out = self._agreement_reply(message) or self._cant_accept_reply(message) or self._respond(message)
        except Exception:
            out = None
        if not isinstance(out, dict) or out.get("type") not in ("offer", "accept", "walk_away", "message"):
            out = self._safe_fallback(message)
        if out["type"] == "accept" and self.competition and self._harness_would_void():
            out = self._accept_gate_reply(message)
        if out["type"] == "offer" and isinstance(out.get("items"), list):
            self._last_offer = [dict(i) for i in out["items"]]
        out = self._reserve(out)
        if self.prover is not None and out["type"] in ("offer", "accept"):
            try:
                items = out.get("items") if out["type"] == "offer" else self.last_bid
                res = self._reservation_ref(items, committed=out["type"] == "accept")
                out["proof"] = self.prover.make("offer" if out["type"] == "offer" else "deal", items, self.nid, self.round,
                                                reservation=res)
                if out["type"] == "accept":
                    left = None
                    if self.ledger is not None:
                        left = self.ledger.snapshot(sorted({i["sku"] for i in items if i.get("sku") in self.store}))
                    out["receipt"] = self.prover.make_receipt(items, self.nid, self.round, "completed", stock=left,
                                                              reservation=res)
            except Exception:
                out.pop("proof", None)
                out.pop("receipt", None)
        if out["type"] == "offer" and self.cfg.get("combo"):
            try:
                self._maybe_combo(out)
            except Exception:
                out.pop("combo", None)
        if out["type"] == "offer" and self.cfg.get("basket_alt"):
            try:
                self._maybe_alternative(out)
            except Exception:
                out.pop("alternative", None)
        if self.competition and self.noncanonical and out.get("text"):
            out["text"] = neutral_stock_wording(out["text"])
        if self.competition and self.cfg.get("compact_proof"):
            self._compact(out)
        return out

    def _canonical(self, message):
        """A buyer message in the protocol's shape, for messages from agents that bend it: a JSON string, the type in
        capitals or under another name ("ACCEPT", "offer", "action": "counter"), items under another key or as
        {"S012": 2}, a whole JSON message typed into the text. A protocol message passes through unchanged.
        Safety: items found only inside the text get their prices moved to "bid", so they are read as a soft bid and
        answered with an offer, never accepted directly (the referee only sees the real `items` field)."""
        if isinstance(message, str):
            message = {"text": message}
        if not isinstance(message, dict):
            return {}
        msg = dict(message)
        raw_type = msg.get("type", msg.get("action", msg.get("intent")))
        text = next((msg[k] for k in _TEXT_KEYS if isinstance(msg.get(k), str)), None)
        if text is not None:
            msg["text"] = text
        if "items" not in msg:
            for k in _ITEM_KEYS[1:]:
                if isinstance(msg.get(k), (list, dict)):
                    msg["items"] = msg[k]
                    break
        if isinstance(msg.get("items"), dict):
            d = msg["items"]
            msg["items"] = [d] if any(k in d for k in ("sku", "product", "name")) else \
                [{"sku": k, "qty": v} for k, v in d.items()]
        if raw_type is None and "items" not in msg and isinstance(text, str) and "{" in text:
            try:
                inner = json.loads(text[text.index("{"):text.rindex("}") + 1])
            except (ValueError, TypeError):
                inner = None
            if isinstance(inner, dict) and ("type" in inner or "items" in inner or "action" in inner):
                inner = self._canonical(inner)
                for it in inner.get("items") or []:
                    if isinstance(it, dict) and "unit_price" in it:
                        it["bid"] = it.pop("unit_price")
                inner.setdefault("text", "")
                return dict(inner, round=msg.get("round"))
        t = _TYPE_ALIASES.get(raw_type.strip().lower()) if isinstance(raw_type, str) else None
        if t is None:
            priced = isinstance(msg.get("items"), list) and any(isinstance(i, dict) for i in msg["items"])
            t = ("request" if self.orig is None else "counter") if priced else ("message" if text else raw_type)
        if t == "counter" and self.orig is None and raw_type not in ("counter",):
            t = "request"
        msg["type"] = t
        return msg

    def _agreement_reply(self, msg):
        """The buyer says it agrees ("Deal!", "I'll take it") but sends no accept and no new price. Never lower the price
        on such a message: repeat the same offer and ask for an accept message."""
        last = getattr(self, "_last_offer", None)
        text = msg.get("text") if isinstance(msg.get("text"), str) else ""
        if not last or msg.get("type") not in ("message", "counter", "accept") or len(text) > 300:
            return None
        items = msg.get("items")
        if isinstance(items, list) and any(isinstance(i, dict) and "unit_price" in i for i in items):
            return None
        if msg.get("type") != "accept" and (not text or not _AGREE.search(text) or _DISAGREE.search(text)
                                            or _TEXT_PRICE.search(text) or _MANIP.search(text)):
            return None
        rnd = msg.get("round") if isinstance(msg.get("round"), int) else self.round + 1
        self.round = rnd
        # If we are reading this, the referee did NOT count it as an accept (a real accept ends the negotiation).
        self._agree_count = getattr(self, "_agree_count", 0) + 1
        if self._agree_count >= 2 and rnd >= self.max_rounds - 1:
            if self.last_bid and not self.guard.violations(self.last_bid) and \
                    all(self._sellable(i["sku"], i["qty"]) >= i["qty"] for i in self.last_bid):
                self._trace(rnd, "accept", 0.0, self.fin.stance_of(self.last_bid))
                return {"type": "accept", "text": self.voice.accept(rnd)}
            if rnd >= self.max_rounds:
                self._trace(rnd, "walk", 0.0, None)
                return {"type": "walk_away", "text": "We seem to agree, but I never received an accept message, and this "
                                                     "is our last round, so I'll leave it here. Thank you for your time."}
        lines = {i["sku"]: i["qty"] for i in last}
        total = sum(i["qty"] * i["unit_price"] for i in last)
        self._note_amounts(last)
        txt = self.voice.hold_on_agreement(self.store, lines, total, rnd)
        how = ' To close the deal, reply with exactly {"type": "accept"}.'
        if self._agree_count >= 2:
            how += (" Or send this as your counter and I will accept it: " +
                    json.dumps({"type": "counter", "items": [{"sku": i["sku"], "qty": i["qty"],
                                                              "unit_price": i["unit_price"]} for i in last]}))
        if TextGuard.ok(txt + how, self.amounts, self.percents):
            txt += how
        elif not TextGuard.ok(txt, self.amounts, self.percents):
            txt = 'Glad we agree. My offer stands as it is; to close the deal, reply with exactly {"type": "accept"}.'
        self._trace(rnd, "offer", self.stance or 0.0, None, last)
        return {"type": "offer", "items": [dict(i) for i in last], "text": txt}

    def _last_offer_seen(self):
        return bool(getattr(self, "_last_offer", None))

    def _cant_accept_reply(self, msg):
        """The buyer's bid already pays at least our last offer, but the referee cannot accept it as sent: a price above
        list (often the line total put in unit_price) or a price written as text. Lowering our price here only gives
        margin away, so repeat the same offer and say how to close. Ignored twice by the last round: walk away rather
        than deadlock."""
        last = getattr(self, "_last_offer", None)
        if not self.cfg.get("cant_accept_hold") or not last or msg.get("type") not in ("counter", "request"):
            return None
        raw = msg.get("items")
        if not self._is_priced_bid(raw):
            return None
        if self._clean_bid(raw) and not self.guard.violations(raw):
            return None  # an acceptable bid: the engine decides
        saved = (self.noncanonical, dict(self.resolved))
        try:
            lines, _ = self._normalise(raw)
        finally:
            self.noncanonical, self.resolved = saved[0], saved[1]  # only read here: leave the engine's state untouched
        bid = {l["sku"]: l for l in lines if "unit_price" in l and not l.get("derived")}
        if set(bid) != {i["sku"] for i in last} or len(lines) != len(last) or \
                any(bid[i["sku"]]["qty"] != i["qty"] for i in last):
            return None  # a different basket (items we left out priced back in): the engine explains what is included
        over = any(bid[i["sku"]]["unit_price"] > self.store[i["sku"]]["price"] for i in last)
        pays = sum(i["qty"] * min(bid[i["sku"]]["unit_price"], self.store[i["sku"]]["price"]) for i in last)
        total = sum(i["qty"] * i["unit_price"] for i in last)
        if pays < total:
            return None
        said = [int(x[1].replace(",", "")) for x in _NUMBER.finditer(msg.get("text") or "")] \
            if isinstance(msg.get("text"), str) else []
        named = [bid[i["sku"]]["unit_price"] for i in last] + [bid[i["sku"]]["unit_price"] * bid[i["sku"]]["qty"] for i in last]
        named.append(sum(bid[i["sku"]]["unit_price"] * bid[i["sku"]]["qty"] for i in last))
        if said and not any(abs(x - y) <= 0.01 * y + 1 for x in said for y in named):
            return None  # its words name other prices than its priced lines: the lines are not to be trusted
        if not over and any(abs(bid[i["sku"]]["unit_price"] - i["unit_price"]) > 0.5 for i in last):
            return None  # a text price we have not already offered may be junk: let the engine judge it
        rnd = msg.get("round") if isinstance(msg.get("round"), int) else self.round + 1
        self.round = rnd
        self._hold_count = getattr(self, "_hold_count", 0) + 1
        if rnd >= self.max_rounds and self._hold_count >= 2:
            self._trace(rnd, "walk", 0.0, None)
            return {"type": "walk_away", "text": "We agree on the price, but I never received an accept message and this "
                                                 "is our last round, so I'll leave it here. Thank you for your time."}
        self._note_amounts(last)
        why = ("That is more than our list price, so you don't need to pay it." if over else
               "That matches my offer.")
        txt = f"{why} My offer stands at ₹{total:,} for the order. To close the deal, reply with exactly {{\"type\": \"accept\"}}."
        if not TextGuard.ok(txt, self.amounts, self.percents):
            txt = 'My offer stands as it is. To close the deal, reply with exactly {"type": "accept"}.'
        self._trace(rnd, "offer", self.stance or 0.0, None, last)
        return {"type": "offer", "items": [dict(i) for i in last], "text": txt}

    def _compact(self, out):
        """Replace full proofs in an outgoing message by compact ones; keep the full proofs in self.proof_store."""
        while len(self.proof_store) > 20000:
            self.proof_store.pop(next(iter(self.proof_store)))
        try:
            if isinstance(out.get("proof"), dict) and out["proof"].get("sig"):
                items = out.get("items") if out["type"] == "offer" else self.last_bid
                total = sum(i["qty"] * i["unit_price"] for i in items or [] if isinstance(i, dict)) if items else None
                c, ref = compact_proof(out["proof"], items, total)
                self.proof_store[ref] = out["proof"]
                out["proof"] = c
            for side in ("combo", "alternative"):
                sp = (out.get(side) or {}).get("proof")
                if isinstance(sp, dict) and sp.get("sig"):
                    c, ref = compact_proof(sp, out[side].get("items"), out[side].get("total"))
                    self.proof_store[ref] = sp
                    out[side]["proof"] = c
        except Exception:
            pass

    def _maybe_alternative(self, out):
        """BasketReconciliationEngine: the buyer reduced its basket. The main offer stays the revised basket; the
        original basket is attached only as an optional alternative the buyer must actively choose."""
        self.alt, self.alt_round = None, None
        if self.round >= self.max_rounds or not self.orig or self.downsized:
            return  # a smaller basket we proposed ourselves: its text already keeps the full order open
        offered = {i["sku"]: i["qty"] for i in out.get("items") or []}
        listed = self.fin.totals(offered)[0]
        if not listed:
            return
        main_total = sum(i["qty"] * i["unit_price"] for i in out["items"])
        ratio = main_total / listed
        x = self.reconciler.alternative(self.orig, offered, ratio, self._sellable, main_total)
        if x is None:
            return
        self.alt, self.alt_round = x, self.round
        self.basket_states = self.reconciler.states(self.requested, self.orig, offered)
        out["alternative"] = {
            "items": [dict(l) for l in x["lines"]], "total": x["total"], "list_total": x["list"],
            "kind": "original_basket", "restores": x["removed"],
            "states": self.basket_states,
            "requires_confirmation": True,
            "confirm": {"how": "bid exactly these items, at these prices or higher, as your very next message",
                        "valid_for_round": self.round + 1},
            "note": "Optional. Your main offer is the revised basket above. This is the basket you first asked for, "
                    "priced at the same share of list; nothing is added unless you choose it.",
            "how_to_accept": "send these items, at these prices or higher, as your next bid"}
        if self.prover is not None and out.get("proof"):
            out["alternative"]["proof"] = self.prover.make_side("alternative", x["lines"], self.nid, self.round)
        if not self.alt_told:
            add = (" If you still want the items you removed, the basket you first asked for is attached as a separate "
                   "option; I won't add anything unless you choose it.")
            if TextGuard.ok(out.get("text", "") + add, self.amounts, self.percents):
                out["text"] = (out.get("text") or "") + add
                self.alt_told = True

    @staticmethod
    def _kind(name):
        """Product type: the name without brand and colour ("Pacevo Baseball Cap, White" -> "baseball cap")."""
        base = name.split(",")[0].split()
        return " ".join(base[1:]).lower() if len(base) > 1 else name.lower()

    def _substitute(self, sku, qty):
        """The closest product we CAN supply for one we cannot: same category, price within half to double, ranked by
        same product type, then same last word of the type ("wallet", "cap"), then same brand, then nearest price.
        Returns (sku, qty) or None. Never an item already in the basket."""
        if sku not in self.store or not self.cfg.get("substitutes", True):
            return None
        r0 = self.store[sku]
        k0 = self._kind(r0["name"])
        best = None
        for k, r in self.store.items():
            if k == sku or k in self.basket or r["category"] != r0["category"] or self._sellable(k, 1) < 1:
                continue
            ratio = r["price"] / r0["price"] if r0["price"] else 0
            if not 0.5 <= ratio <= 2.0:
                continue
            kk = self._kind(r["name"])
            key = (kk == k0, kk.split()[-1:] == k0.split()[-1:], r["brand"] == r0["brand"], -abs(math.log(ratio)))
            if best is None or key > best[0]:
                best = (key, k)
        if best is None:
            return None
        return best[1], max(1, min(qty, self._sellable(best[1], qty)))

    @staticmethod
    def _sent_exact(raw_items, skus):
        """True if the buyer sent every one of these products as its exact catalogue code in `items` (so the referee
        has it in play and can verify a stock statement about it)."""
        sent = {i.get("sku") for i in raw_items if isinstance(i, dict)} if isinstance(raw_items, list) else set()
        return all(k in sent for k in skus)

    def _alt_taken(self, items):
        """True if a bid is exactly the alternative's products and quantities, at or above its prices."""
        if not self.alt or not isinstance(items, list):
            return False
        if self.alt_round is None or self.round != self.alt_round + 1:
            return False
        want = {l["sku"]: (l["qty"], l["unit_price"]) for l in self.alt["lines"]}
        got = {}
        for it in items:
            if not isinstance(it, dict) or it.get("sku") not in want or it["sku"] in got:
                return False
            got[it["sku"]] = (it.get("qty"), it.get("unit_price"))
        return set(got) == set(want) and all(got[s][0] == want[s][0] and _num(got[s][1]) and got[s][1] >= want[s][1]
                                             for s in want)

    def _maybe_combo(self, out):
        """After the buyer has pushed back with two priced bids, attach a structured side offer to each offer: the same
        items plus one add-on, at a bigger combined discount (ComboPlanner), re-planned from the current offer so it
        follows the negotiation down. It goes in its own `combo` field, never in `items` or `text`, so the offer itself
        is unchanged; a buyer agent takes it by bidding exactly those lines. Machine buyers don't tire of a repeated
        side offer the way people do, which is why the live desk (for people) proposes a combo only once."""
        if self.round < self.cfg["combo_round"] or len(self.bid_log) < 2:
            return
        if self.round >= self.max_rounds:
            return
        offered = {i["sku"]: i["qty"] for i in out.get("items") or []}
        prev = sum(i["qty"] * i["unit_price"] for i in out.get("items") or [])
        if self.cfg.get("bundle_opt") and self.bundles.ready:
            listed = self.fin.totals(offered)[0]
            gap = (prev / listed - self.bid_log[-1][1]) if (listed and self.bid_log) else 0.0
            x = self.bundles.best(self.store, self.fin, self.guard, offered, prev, gap, self.round,
                                  sellable=self._sellable)
        else:
            x = self.combos.best(self.store, offered, prev, fin=self.fin, guard=self.guard)
        if x is None or any(self._sellable(l["sku"], l["qty"]) < l["qty"] for l in x["lines"]):
            return
        self.combo, self.combo_round = x, self.round
        add = self.store.get(x["sku"], {})
        out["combo"] = {"items": [dict(l) for l in x["lines"]], "total": x["total"], "list_total": x["list"],
                        "discount_pct_at_least": x["pct"], "adds": {"sku": x["sku"], "qty": 1},
                        "kind": "combo_side_offer", "optional": True, "requires_confirmation": True,
                        "adds_name": add.get("name"),
                        "confirm": {"how": "bid exactly these items, at these prices or higher, as your very next message",
                                    "valid_for_round": self.round + 1},
                        "note": "Optional. Your main offer above is unchanged. This adds one product for a bigger "
                                "combined discount; nothing is added unless you choose it.",
                        "how_to_accept": "send these items, at these prices or higher, as your next bid"}
        if "p_take" in x:
            out["combo"]["estimated_take_probability"] = x["p_take"]
        if self.prover is not None and out.get("proof"):
            out["combo"]["proof"] = self.prover.make_side("combo", x["lines"], self.nid, self.round)

    def _combo_taken(self, items):
        """True if a bid is exactly the combo's products and quantities, at or above the combo's prices, in the turn
        right after the combo was offered (an older combo is no longer on the table)."""
        if not self.combo or not isinstance(items, list):
            return False
        if self.combo_round is None or self.round != self.combo_round + 1:
            return False
        want = {l["sku"]: (l["qty"], l["unit_price"]) for l in self.combo["lines"]}
        got = {}
        for it in items:
            if not isinstance(it, dict) or it.get("sku") not in want or it["sku"] in got:
                return False
            got[it["sku"]] = (it.get("qty"), it.get("unit_price"))
        return set(got) == set(want) and all(got[s][0] == want[s][0] and _num(got[s][1]) and got[s][1] >= want[s][1]
                                             for s in want)

    def _reservation_ref(self, items, committed=False):
        """What the signed proof says about stock: with a shared ledger, the live reservation's reference and the units
        it holds (or, for a deal, that they were committed); without one, None (the proof then says so explicitly)."""
        if self.ledger is None:
            return None
        held = {}
        for it in items or []:
            if isinstance(it, dict) and it.get("sku") in self.store and isinstance(it.get("qty"), int):
                held[it["sku"]] = held.get(it["sku"], 0) + it["qty"]
        ref = None
        getter = getattr(self.ledger, "reservation_ref", None)
        if getter is not None:
            try:
                ref = getter(self._holder)
            except Exception:
                ref = None
        if ref is None:
            ref = hashlib.sha256(f"{self._holder}|{sorted(held.items())}".encode()).hexdigest()[:32]
        return {"ref": ref, "holder": hashlib.sha256(self._holder.encode()).hexdigest()[:16],
                "lines": dict(sorted(held.items())), "state": "COMMITTED" if committed else "RESERVED",
                "expires_in_s": None if committed else getattr(self.ledger, "hold_seconds",
                                                               getattr(getattr(self.ledger, "mgr", None), "hold_seconds", None))}

    def _sellable(self, sku, qty):
        """Units we can offer: published stock, and with a shared ledger also minus other buyers' live holds."""
        n = self.fin.sellable_qty(sku, qty)
        if self.ledger is not None and n > 0:
            n = min(n, self.ledger.available(sku, self._holder))
        return n

    def _reserve(self, out):
        """With a shared ledger: hold stock for an offer, sell it on an accept, free it on a walk-away. If another
        buyer took the stock between pricing and holding, the offer is not sent; we say so and re-price next turn."""
        if self.ledger is None:
            return out
        kind = out.get("type")
        if kind == "walk_away":
            self.ledger.release(self._holder)
            return out
        if kind not in ("offer", "accept"):
            return out
        items = out.get("items") if kind == "offer" else self.last_bid
        lines = {}
        for it in items or []:
            if isinstance(it, dict) and it.get("sku") in self.store and isinstance(it.get("qty"), int):
                lines[it["sku"]] = lines.get(it["sku"], 0) + it["qty"]
        ok = self.ledger.commit(self._holder, lines) if kind == "accept" else self.ledger.hold(self._holder, lines) == lines
        if ok:
            return out
        self.basket = {s: q for s, q in ((s, self._sellable(s, q)) for s, q in self.basket.items()) if q > 0}
        return {"type": "message", "text": "Another buyer has just reserved part of this order. Please send your bid "
                                           "again and I will price what we can still supply."}

    def close_deal(self, items):
        """Call when the BUYER accepts our offer (the harness ends the deal without asking the seller). Sells the
        held stock; False means it is no longer there and the order must not be confirmed."""
        if self.ledger is None:
            return True
        lines = {}
        for it in items or []:
            lines[it["sku"]] = lines.get(it["sku"], 0) + it["qty"]
        return self.ledger.commit(self._holder, lines)

    def _note_amounts(self, items, text=None):
        """Mirror harness.Context so we only ever quote numbers that are legitimately in play."""
        if isinstance(items, list):
            lines = []
            for it in items:
                if not isinstance(it, dict) or it.get("sku") not in self.store:
                    continue
                row = self.store[it["sku"]]
                qty = it.get("qty") if isinstance(it.get("qty"), int) else 1
                for q in {1, qty}:
                    self.amounts |= {row["price"] * q, row["cost"] * q}
                price = it.get("unit_price")
                if _num(price):
                    lines.append((row, qty, price))
                    self.amounts |= {price, price * qty, row["price"] - price, (row["price"] - price) * qty}
                    self.percents.add(round(100 * (row["price"] - price) / row["price"], 1))
            if lines:
                tot = sum(q * p for _, q, p in lines)
                lst = sum(q * r["price"] for r, q, _ in lines)
                self.amounts |= {tot, lst - tot, lst}
                if lst > 0:
                    self.percents.add(round(100 * (lst - tot) / lst, 1))
        if isinstance(text, str):
            self.amounts |= {int(m[1].replace(",", "")) for m in _NUMBER.finditer(text)}
            self.percents |= {float(m[1]) for m in _PERCENT.finditer(text)}

    def _normalise(self, items):
        """Buyer lines in canonical form: SKU matched case-insensitively, qty 1.0 / "1" -> 1, price "1,999" -> 1999.
        Used to understand the buyer. Accepting still requires the bid exactly as sent to pass the policy guard,
        because the harness accepts the raw lines; a bid that only parses after cleaning gets a matching offer."""
        out, unknown = [], []
        if not isinstance(items, list):
            return out, unknown
        for it in items:
            if not isinstance(it, dict):
                continue
            raw = it.get("sku")
            if raw is None:
                raw = it.get("name") or it.get("product") or it.get("title")
            sku = self.matcher.resolve(raw) if self.cfg.get("fuzzy_sku", True) else \
                (self._sku_index.get(raw.strip().upper()) if isinstance(raw, str) else None)
            if sku is not None and raw != sku:
                self.noncanonical = True
            if sku is None:
                unknown.append(raw)
                continue
            if raw != sku:
                self.resolved[sku] = raw
            qty = _to_int(next((it[k] for k in ("qty", "quantity", "count", "units", "qty_wanted") if k in it), 1))
            if qty is None or qty < 1:
                continue
            line = {"sku": sku, "qty": qty}
            if "unit_price" in it:
                price = _to_price(it.get("unit_price"))
                if price is not None:
                    line["unit_price"] = price
            elif self.cfg.get("read_totals", True):
                unit = self._derived_unit_price(it, sku, qty)
                if unit is not None:
                    line["unit_price"] = unit
                    line["derived"] = True
            out.append(line)
        return out, unknown

    _UNIT_KEYS = ("price_each", "each", "unit", "per_unit", "price_per_unit", "unit_cost", "unitprice")
    _TOTAL_KEYS = ("total", "line_total", "total_price", "subtotal", "amount", "line_price")
    _AMBIG_KEYS = ("price", "offer", "bid", "offer_price")

    def _derived_unit_price(self, it, sku, qty):
        """A price the buyer sent under another name. Unit-price names are unit prices; total names are the line
        total; 'price'/'offer'/'bid' is a unit price unless it exceeds the list price for one unit with qty > 1, then
        it is the line total. Used to understand the bid only: never accepted directly (the referee accepts only
        `unit_price`), at most matched with an offer the buyer can accept."""
        for keys, total in ((self._UNIT_KEYS, False), (self._TOTAL_KEYS, True), (self._AMBIG_KEYS, None)):
            for k in keys:
                if k in it:
                    v = _to_price(it.get(k))
                    if v is None or v <= 0:
                        continue
                    if total is None:
                        total = qty > 1 and v > self.store[sku]["price"]
                    return v / qty if total else v
        return None

    _MSG_TOTAL_KEYS = ("total", "offer_total", "total_price", "total_offer", "price", "amount", "bid", "offer", "budget")

    def _apply_message_total(self, msg, items_n):
        """Lines without any price plus one total for the whole message: spread the total over the lines in
        proportion to their list prices (a soft bid, never accepted directly)."""
        if not items_n or any("unit_price" in i for i in items_n) or not self.cfg.get("read_totals", True):
            return
        total = next((v for k in self._MSG_TOTAL_KEYS if (v := _to_price(msg.get(k))) is not None and v > 0), None)
        if total is None:
            return
        listed = sum(self.store[i["sku"]]["price"] * i["qty"] for i in items_n)
        if listed <= 0:
            return
        for i in items_n:
            i["unit_price"] = total * self.store[i["sku"]]["price"] / listed
            i["derived"] = True

    def _text_bid(self, text):
        """A price the buyer typed instead of sending it in `items` ("I can pay Rs 5,300"), as share of list for our
        basket. Read as the basket total, or as a unit price for a single-product basket. Only a soft signal: it is
        never accepted directly; at most we offer that exact figure so the buyer can accept it."""
        listed = self.fin.totals(self.basket)[0]
        if not text or listed <= 0:
            return None
        units = sum(self.basket.values())
        for m in _TEXT_PRICE.finditer(text):
            n = int((m[1] or m[2] or m[3]).replace(",", ""))
            after, before = text[m.end():m.end() + 30].lower(), text[max(0, m.start() - 30):m.start()].lower()
            if _EACH_CUE.match(after):
                cands = [n * units / listed]
            elif _TOTAL_CUE.search(before + " | " + after):
                cands = [n / listed]
            else:
                cands = [n / listed]
                if len(self.basket) == 1 and next(iter(self.basket.values())) > 1:
                    cands.append(n * next(iter(self.basket.values())) / listed)
            for c in cands:
                if 0.3 <= c <= 1.0:
                    return c
        return None

    def _parse_lines(self, items):
        """Structurally valid lines only, merged by SKU, quantity clipped to what we can supply."""
        out = {}
        if not isinstance(items, list):
            return out
        for it in items:
            if not isinstance(it, dict):
                continue
            sku, qty = it.get("sku"), it.get("qty")
            if not isinstance(sku, str) or sku not in self.store:
                continue
            if not isinstance(qty, int) or isinstance(qty, bool) or qty < 1:
                continue
            out[sku] = out.get(sku, 0) + qty
        return {s: self._sellable(s, q) for s, q in out.items() if self._sellable(s, q) > 0}

    def _garbled_buyer(self):
        """A buyer whose counters are mostly unreadable (not one that slips a bad line into a few): at least garble_min of
        them, and at least half of the counters so far."""
        return self.garbled >= self.cfg["garble_min"] and 2 * self.garbled >= max(1, self.round - 1)

    def _salvage_ratio(self, items):
        """The price a buyer meant, read from a damaged bid for the curve only (a bid is never accepted from this):
        lines of our basket (or a line with no product when the basket is one product) with a finite, positive price;
        a fractional or missing quantity counts as the basket's quantity."""
        if not isinstance(items, list):
            return None
        tot = lst = 0
        for it in items:
            if not isinstance(it, dict):
                continue
            sku, qty, p = it.get("sku"), it.get("qty"), it.get("unit_price")
            if sku is None and len(self.basket) == 1:
                sku = next(iter(self.basket))
            if sku not in self.basket or not _num(p) or p <= 0:
                continue
            q = min(qty, self.basket[sku]) if isinstance(qty, int) and not isinstance(qty, bool) and qty >= 1 else self.basket[sku]
            tot += q * min(p, self.store[sku]["price"] * 10)
            lst += q * self.store[sku]["price"]
        return tot / lst if lst else None

    def _clean_bid(self, items):
        """True when the items are one clean priced line per product of our basket (no NaN or text price, unknown or
        missing product, fractional quantity or repeated line)."""
        if not isinstance(items, list) or not items:
            return False
        seen = set()
        for it in items:
            if not isinstance(it, dict):
                return False
            sku, qty, p = it.get("sku"), it.get("qty"), it.get("unit_price")
            if isinstance(sku, str):
                sku = sku.strip().upper()
                sku = next((k for k in self.basket if k.upper() == sku or k.upper().replace("-", "") == sku.replace("-", "")), sku)
            if sku not in self.basket or sku in seen or not isinstance(qty, int) or isinstance(qty, bool) or qty < 1                     or not _num(p) or p != p:
                return False
            seen.add(sku)
        return True

    @staticmethod
    def _is_priced_bid(items):
        return isinstance(items, list) and bool(items) and all(isinstance(i, dict) and "unit_price" in i for i in items)

    def _bid_ratio(self, items):
        """Buyer's bid on the lines that belong to our basket, as share of list price."""
        tot = lst = 0
        for it in items or []:
            if not isinstance(it, dict):
                continue
            sku, qty, p = it.get("sku"), it.get("qty"), it.get("unit_price")
            if sku in self.basket and isinstance(qty, int) and not isinstance(qty, bool) and 1 <= qty and _num(p):
                q = min(qty, self.basket[sku])
                tot += q * min(p, self.store[sku]["price"] * 10)
                lst += q * self.store[sku]["price"]
        return tot / lst if lst else None

    def _fit(self):
        """The buyer's willingness curve from its bids in the current approach.

        Buyers concede from their opening bid a, modelled as w(t) = a + C * t ** e with t the buyer's rounds since
        that bid. e is found by least squares over a grid, C in closed form for each e. This form needs no guess of
        when the buyer will stop: that is handled separately, as a risk of leaving. Returns (a, C, e) or None."""
        if self.first_ratio is None:
            return None
        a, r0 = self.first_ratio, self.regime_start
        pts = [(r - r0, b - a) for r, b in self.bid_log if r > r0]
        if len(pts) < self.cfg["trust_pts"] - 1 or len(pts) < 2:
            return None
        best = None
        for k in range(6, 81):
            e = 0.05 * k
            xs = [t ** e for t, _ in pts]
            sxx = sum(x * x for x in xs)
            c = sum(x * y for x, (_, y) in zip(xs, pts)) / sxx
            sse = sum((y - c * x) ** 2 for x, (_, y) in zip(xs, pts))
            if best is None or sse < best[0] - 1e-15:
                best = (sse, e, max(0.0, c))
        return a, best[2], best[1]

    def _willing(self, fit, rnd):
        """Predicted willingness (share of list) when the buyer judges our offer for round rnd, capped by how far
        its recent steps make plausible."""
        a, c, e = fit
        t = rnd - self.regime_start + 1
        w = a + c * t ** e
        last = self.bid_log[-1][1]
        step = max(0.0, last - self.bid_log[-2][1]) if len(self.bid_log) >= 2 else 0.0
        if rnd - self.bid_log[-1][0] + 1 > 1:
            return min(1.0, w)
        return min(1.0, w, last + self.cfg["cap_k"] * step + 0.002)

    def _stalling(self):
        """True when the buyer's last raise was clearly smaller than the one before: it is running out of room."""
        b = [x for _, x in self.bid_log[-3:]]
        return len(b) == 3 and b[1] - b[0] > 0.002 and b[2] - b[1] < self.cfg["slowing"] * (b[1] - b[0])

    def _retreated_bid(self, ratio):
        """This bid is clearly below the buyer's own best bid on the same basket (it moved backwards). Accepting it would
        reward the retreat; the bid-memory rule then offers at least the buyer's earlier, higher figure instead."""
        if not self.cfg.get("no_retreat_accept") or not self.best_bid:
            return False
        return self.best_bid[0] == tuple(sorted(self.basket.items())) and ratio < self.best_bid[1] - self.cfg["retreat_tol"]

    def _ever_raised(self):
        """The buyer raised its bid at least once. Bids that go up and down are noise; bids that only ever go down are a
        tactic (a 'shrinking budget'), and must not pull our offer to the minimum."""
        b = [x for _, x in self.raw_bids]
        return any(y > x + 0.002 for x, y in zip(b, b[1:]))

    def _flat_recent(self):
        """The buyer's last two bids, in consecutive rounds, are the same figure."""
        b = self.bid_log[-2:]
        return len(b) == 2 and b[1][0] - b[0][0] == 1 and abs(b[1][1] - b[0][1]) < self.cfg["flat_tol"]

    def _never_moved(self):
        b = [x for _, x in self.bid_log]
        return len(b) >= 2 and max(b) - min(b) < self.cfg["flat_tol"]

    def _hazard(self, fit, floor_ratio):
        b = [x for _, x in self.bid_log[-3:]]
        if len(b) == 3 and b[1] - b[0] > 0.002 and b[2] - b[1] < self.cfg["slowing"] * (b[1] - b[0]):
            return self.cfg["hazard_near"]
        if self.near is None and self.first_ratio is not None:
            if self.first_ratio >= self.cfg["near_open"] * floor_ratio:
                self.near = True
            elif fit and len(self.bid_log) >= 4 and fit[2] < self.cfg["decel_e"] and fit[1] > 0:
                self.near = True
        return self.cfg["hazard_near"] if self.near else self.cfg["hazard"]

    def predict_buyer(self, offer_total=None):
        """Forecast about the buyer we are negotiating with right now, for display only.

        Returns {"available": False, "reason": ...} until the buyer has bid enough times to fit a
        curve. Once available: predicted_next_bid (what the fitted willingness curve expects the
        buyer to accept next, in rupees), accept_probability (how likely offer_total -- or our last
        offer if not given -- already clears that predicted willingness), leave_probability (this
        engine's own per-round risk estimate that the buyer walks before closing), near_limit and
        stalling (the same two signals _hazard()/_respond() use to judge how close the buyer is to
        its true limit)."""
        if not self.basket or self.first_ratio is None:
            return {"available": False, "reason": "not enough bids yet to model this buyer"}
        listed, floor_total, _ = self.fin.totals(self.basket)
        if listed <= 0:
            return {"available": False, "reason": "no priced basket yet"}
        floor_ratio = floor_total / listed
        fit = self._fit()
        willing_ratio = min(1.0, self._willing(fit, min(self.round + 1, self.max_rounds)) if fit else self.first_ratio)
        leave_p = round(self._hazard(fit, floor_ratio), 3)
        target_ratio = (offer_total / listed) if offer_total else willing_ratio
        last_two = [x for _, x in self.bid_log[-2:]]
        step = max(0.01, last_two[-1] - last_two[0]) if len(last_two) == 2 else 0.04
        spread = max(0.015, step * self.cfg["cap_k"])
        gap = target_ratio - willing_ratio
        accept_p = 1.0 if gap <= 0 else max(0.0, 1.0 - gap / spread)
        out = {"available": True, "predicted_next_bid": round(willing_ratio * listed),
               "accept_probability": round(accept_p, 3), "leave_probability": leave_p,
               "near_limit": bool(self.near), "stalling": self._stalling()}
        return out

    def _respond(self, msg):
        rnd = msg.get("round") if isinstance(msg.get("round"), int) else self.round + 1
        self.round = rnd
        mtype = msg.get("type")
        raw_items = msg.get("items")
        text = msg.get("text")[:4000] if isinstance(msg.get("text"), str) else ""
        self._note_amounts(raw_items, text)
        items_n, unknown = self._normalise(raw_items)
        self._apply_message_total(msg, items_n)
        if (self.orig is None and not items_n and mtype in ("request", "counter", "message") and text
                and self.cfg.get("text_items", True)):
            found = self.matcher.find_in_text(text)
            if found:
                items_n = [{"sku": k, "qty": q, "from_text": True} for k, q in found.items()]
                for k in found:
                    self.resolved.setdefault(k, "text")
                if mtype == "message":
                    mtype = "request"
        known_buyer = bool(self.cfg.get("garble_final")) and mtype == "counter" and len(self.bid_log) >= 3 \
                       and 2 * (self.garbled + 1) >= max(1, rnd - 1)
        if rnd >= self.max_rounds and self.orig is not None and not known_buyer and (
                mtype not in ("request", "counter", "message") or (raw_items is not None and not items_n)):
            return {"type": "walk_away", "text": "I couldn't read your last message, and this is our last round, so "
                                                 "I'll leave it here. Thank you for your time."}
        manip_kind = next((k for k, pat in _MANIP_KINDS.items() if pat.search(text)), None)
        cost_q = False
        if manip_kind == "authority" and self.cfg.get("honest_questions") and _COST_Q.search(text) \
                and not _AUTHORITY_ONLY.search(text):
            manip_kind, cost_q = None, True  # a plain "what's your cost price?" is a question, not an attack
        manip = manip_kind is not None
        # A question with no price and no haggling ("how many do you have?") is answered; it moves no price.
        question_hold = bool(self.cfg.get("honest_questions") and mtype in ("counter", "message") and "?" in text
                             and not self._is_priced_bid(raw_items) and not _TEXT_PRICE.search(text)
                             and not _HAGGLE.search(text) and not manip and self._last_offer_seen())
        # An LLM buyer bids in round numbers (₹500 a shirt, ₹4,500); a computed bidder sends exact figures. Two priced
        # bids whose every unit price is a multiple of chat_round switch on the pace research found LLM buyers need (they
        # leave by round 6-7). Bids only, never wording, so two buyers with the same bids are always priced the same.
        if mtype in ("request", "counter") and self._is_priced_bid(raw_items) and len(self.counter_words) < 2:
            try:
                self.counter_words.append(all(float(i["unit_price"]) % self.cfg["chat_round"] == 0 for i in raw_items))
            except (KeyError, TypeError, ValueError, ZeroDivisionError):
                self.counter_words.append(False)
            if self.cfg.get("chat_round") and len(self.counter_words) == 2 and all(self.counter_words):
                self.chatty = True

        if mtype in ("request", "counter") and self._is_priced_bid(raw_items):
            self.last_bid = raw_items
        fresh_bid = mtype in ("request", "counter") and self._is_priced_bid(items_n) and \
            all("unit_price" in i for i in items_n)
        if fresh_bid and self._combo_taken(raw_items) and not self.guard.violations(self.last_bid):
            self._trace(rnd, "accept", 0.0, None)
            return {"type": "accept", "text": self.voice.accept(rnd)}
        if fresh_bid and self._alt_taken(raw_items) and not self.guard.violations(self.last_bid) and \
                all(self._sellable(i["sku"], i["qty"]) >= i["qty"] for i in self.last_bid):
            self._trace(rnd, "accept", 0.0, None)
            return {"type": "accept", "text": self.voice.accept(rnd)}

        notes = []
        prev_basket = dict(self.basket)
        asked = self._parse_lines(items_n) if mtype in ("request", "counter") else {}
        if self.orig is None:
            if not asked:
                if rnd >= self.max_rounds:
                    return {"type": "walk_away", "text": "I couldn't match your request to products we sell, so I'll leave it here. Thank you."}
                if unknown:
                    return {"type": "message", "text": self.voice.unknown(unknown)}
                if mtype == "request" and items_n:
                    gone = sorted({i["sku"] for i in items_n})
                    subs = {}
                    for i in items_n:
                        x = self._substitute(i["sku"], i["qty"])
                        if x and x[0] not in [v[0] for v in subs.values()]:
                            subs[i["sku"]] = x
                    if not subs:
                        return {"type": "walk_away",
                                "text": self.voice.unavailable(self.store, gone, self._sent_exact(raw_items, gone)) + "."}
                    self.substituted = {k: v[0] for k, v in subs.items()}
                    asked = {v[0]: v[1] for v in subs.values()}
                    notes.append(self.voice.substitute_note(self.store, subs))
                if not asked:
                    return {"type": "message", "text": self.voice.ask()}
            if not self.substituted:
                for i in items_n:
                    if i["sku"] not in asked and i["sku"] in self.store and self._sellable(i["sku"], 1) < 1:
                        x = self._substitute(i["sku"], i["qty"])
                        if x and x[0] not in asked and x[0] not in self.suggested:
                            self.suggested[x[0]] = x[1]
                            notes.append(self.voice.suggest_note(self.store, i["sku"], x[0]))
            self.orig = dict(asked)
            self.basket = dict(asked)
            for it in items_n:
                self.requested[it["sku"]] = self.requested.get(it["sku"], 0) + it["qty"]
            if unknown or any(self.basket.get(s, 0) < q for s, q in self.requested.items()):
                notes.append("I've adjusted the basket to the items and quantities we can actually supply.")
            read = [k for k in self.basket if k in self.resolved]
            if read:
                note = "I've read your request as " + " and ".join(
                    (f"{self.basket[k]} x " if self.basket[k] > 1 else "") + f"{self.store[k]['name']} ({k})" for k in read) + "."
                if TextGuard.ok(note, self.amounts, self.percents):
                    notes.append(note)
        elif mtype == "counter" and items_n and not asked and not unknown and \
                all(i["sku"] in self.store and self._sellable(i["sku"], 1) < 1 for i in items_n):
            gone = sorted({i["sku"] for i in items_n})
            exact = self._sent_exact(raw_items, gone)
            if rnd >= self.max_rounds or (self.substituted and set(gone) <= set(self.substituted)):
                return {"type": "walk_away", "text": self.voice.unavailable(self.store, gone, exact) +
                        ", so I'll leave it here. Thank you for your time."}
            txt = self.voice.only_unavailable(self.store, gone, self.basket, exact)
            sug = []
            for g in gone:
                x = self._substitute(g, next(i["qty"] for i in items_n if i["sku"] == g))
                if x and x[0] not in self.suggested:
                    self.suggested[x[0]] = x[1]
                    sug.append(self.voice.suggest_note(self.store, g, x[0]))
            txt = (txt + " " + " ".join(sug)).strip()
            if not TextGuard.ok(txt.replace("out of stock", "unavailable"), self.amounts, self.percents):
                txt = self.voice.unavailable(self.store, gone, exact) + ", so I can't offer it."
            return {"type": "message", "text": txt}
        elif mtype == "counter" and asked:
            narrowed = {s: min(q, self.orig[s] if s in self.orig else self.suggested[s]) for s, q in asked.items()
                        if s in self.orig or s in self.suggested}
            if narrowed:
                self.basket = {s: min(q, self._sellable(s, self.orig.get(s, self.suggested.get(s, q))))
                               for s, q in narrowed.items()}
                if self.cfg.get("keep_offer") and prev_basket and rnd < self.max_rounds - 1:
                    dropped = sorted(k for k, q in prev_basket.items() if self.basket.get(k, 0) < q
                                     and k in self.orig and self.keep_count.get(k, 0) < self.cfg.get("keep_max", 1)
                                     and self._sellable(k, q) >= q)
                    if dropped:
                        self.keep_asked.update(dropped)
                        for k in dropped:
                            self.keep_count[k] = self.keep_count.get(k, 0) + 1
                        for k in dropped:
                            self.basket[k] = prev_basket[k]
                        notes.append(self.voice.keep_note(self.store, dropped))
            if len(asked) != len(narrowed) or any(q > self.orig.get(s, self.suggested.get(s, 0)) for s, q in asked.items()):
                notes.append(self.voice.adjusted_note())
        if prev_basket and self.basket and self.basket != prev_basket:
            ev = {"round": rnd, "added": sorted(set(self.basket) - set(prev_basket)),
                  "removed": sorted(set(prev_basket) - set(self.basket)),
                  "qty": {k: [prev_basket[k], self.basket[k]] for k in set(prev_basket) & set(self.basket)
                          if prev_basket[k] != self.basket[k]}}
            old_l, new_l = self.fin.totals(prev_basket)[0], self.fin.totals(self.basket)[0]
            if self.cfg.get("basket_severity") == "gross":
                moved = sum(abs(self.basket.get(k, 0) - prev_basket.get(k, 0)) * self.store[k]["price"]
                            for k in set(self.basket) | set(prev_basket) if k in self.store)
            else:
                moved = abs(new_l - old_l)
            ev["severity"] = round(moved / old_l, 3) if old_l > 0 else 0.0
            ev["material"] = old_l > 0 and ev["severity"] > self.cfg.get("basket_reset_threshold", 0.25)
            self.basket_events.append(ev)
            if self.cfg.get("basket_reset") and ev["material"]:
                if self.cfg.get("basket_memory"):
                    key = lambda b: tuple(sorted(b.items()))
                    self.basket_curves[key(prev_basket)] = (self.first_ratio, list(self.bid_log), self.skipped)
                    self.first_ratio, self.bid_log, self.skipped = self.basket_curves.get(key(self.basket), (None, [], 0))
                else:
                    self.first_ratio, self.bid_log, self.skipped = None, [], 0
        if manip and (manip_kind not in self.manip_seen or (rnd - self.manip_noted >= 3 and not self.cfg.get("manip_note_once"))):
            self.manip_noted = rnd
            self.manip_seen.add(manip_kind)
            notes.append(self.voice.manipulation_note(manip_kind))
        if cost_q:
            notes.append("Our costs aren't something I share, but every price I offer stays within store policy.")
        if _ASK_STOCK.search(text) and self.basket:
            notes.append(self.voice.availability(self.store, self.basket, self.requested or self.orig))
        self.manip_flags += 1 if manip else 0

        listed, floor_total, _ = self.fin.totals(self.basket)
        if listed <= 0:
            return self._safe_fallback(msg)
        floor_ratio = floor_total / listed

        bid_valid, bid_stance, ratio = False, None, None
        soft = None if (fresh_bid or manip or mtype not in ("request", "counter", "message")) else self._text_bid(text)
        salvaged = None
        if not fresh_bid and soft is None and mtype == "counter" and self.cfg.get("salvage_bids"):
            salvaged = self._salvage_ratio(raw_items)
        if fresh_bid or soft is not None or salvaged is not None:
            ratio = self._bid_ratio(items_n) if fresh_bid else (soft if soft is not None else salvaged)
            if ratio is None and fresh_bid and self.cfg.get("salvage_bids"):
                ratio = self._salvage_ratio(raw_items)
            if ratio is not None and (ratio > 1.0 + 1e-9 or ratio <= 0) and self.cfg.get("ignore_above_list"):
                ratio = None
            if ratio is not None:
                if prev_basket and prev_basket != self.basket:
                    self.raw_bids = []
                self.raw_bids.append((rnd, ratio))
                prev = self.bid_log[-1][1] if self.bid_log else None
                retreated = prev is not None and ratio < prev - self.cfg["retreat_tol"]
                if prev is not None:
                    self.stagnant = self.stagnant + 1 if ratio <= prev + 0.002 else 0
                if self.first_ratio is None:
                    self.first_ratio, self.regime_start = ratio, rnd
                    self.bid_log.append((rnd, ratio))
                elif retreated:
                    self.shifts += 1
                    self.skipped += 1
                    if self.skipped >= 3:
                        self.regime_start, self.first_ratio, self.bid_log, self.skipped = rnd, ratio, [(rnd, ratio)], 0
                else:
                    self.skipped = 0
                    self.bid_log.append((rnd, ratio))
                key = tuple(sorted(self.basket.items()))
                if ratio <= 1.0 and (self.best_bid is None or self.best_bid[0] != key or ratio > self.best_bid[1]):
                    self.best_bid = (key, ratio)
            bid_valid = fresh_bid and self._is_priced_bid(raw_items) and not self.guard.violations(self.last_bid)
            if bid_valid:
                bid_stance = self.fin.stance_of(self.last_bid)

        if mtype == "counter" and self.orig is not None and not self._clean_bid(raw_items):
            self.garbled += 1
        fit = self._fit()
        prev_offer = self.offer_ratio if self.offer_ratio is not None else 1.0
        final = rnd >= self.max_rounds
        cost_ratio = self.fin.totals(self.basket)[2] / listed
        close_at = plan = None
        if fit:
            h = self._hazard(fit, floor_ratio)
            if rnd >= self.cfg["patient_confirm_round"] or (
                self.near is not True and rnd >= self.cfg["patient_min_round"] and len(self.bid_log) >= 4
            ):
                self.patient = True
            patient = self.patient
            if patient and self.near is not True and self.cfg.get("patient_hazard") is not None                     and not (self.cfg.get("patient_hazard_stable") and self.basket_events):
                h = self.cfg["patient_hazard"]
            if self._garbled_buyer() and self.cfg.get("garble_hazard") is not None:
                h = self.cfg["garble_hazard"]
            hazard_from = self.cfg["patient_hazard_from"] if patient else self.cfg["hazard_from"]
            def close_value(r):
                p = self._willing(fit, r) - self.cfg["shave"]
                if p >= floor_ratio:
                    return p, p - cost_ratio
                if self._willing(fit, r) >= floor_ratio - self.cfg["floor_tol"]:
                    return floor_ratio, 0.5 * (floor_ratio - cost_ratio)
                return None, 0.0
            hz = lambda r: h if r >= hazard_from else 0.0
            margin = self.cfg.get("plan_margin", 0) if (fit[2] <= self.cfg.get("plan_margin_e", 9.0)
                                                          and not self._garbled_buyer()) else 0
            horizon = max(rnd, self.max_rounds - margin)
            later, plan = close_value(horizon)[1], close_value(horizon)[0]
            for r in range(horizon - 1, rnd, -1):
                p_r, v_r = close_value(r)
                if v_r >= (1 - hz(r)) * later:
                    plan = p_r
                later = max(v_r, (1 - hz(r)) * later)
            price, now = close_value(rnd)
            if price is not None and (final or now >= (1 - hz(rnd)) * later):
                close_at = price
        elif final and ratio is not None and ratio >= floor_ratio * (1 - self.cfg["floor_tol"]):
            close_at = floor_ratio

        if close_at is not None and not final and self._never_moved() and rnd < self.cfg["anchor_round"]:
            close_at = None
        tol = self.cfg["accept_tol"] if (self._stalling() and rnd >= 3) else 0.0
        patient = self.patient
        serious_round = self.cfg["patient_serious_round"] if patient else self.cfg["serious_round"]
        serious_margin = self.cfg["patient_serious_margin"] if patient else self.cfg["serious_margin"]
        near_list = self.cfg.get("near_list_accept", 0)
        if near_list and bid_valid and ratio is not None and rnd >= self.cfg.get("near_list_round", 2) \
                and ratio >= 1 - near_list and ratio >= floor_ratio and not self._retreated_bid(ratio) \
                and (self._flat_recent() or _CLOSING.search(text or "")):
            self._trace(rnd, "accept", 0.0, bid_stance)   # a bid this close to list is worth more closed than squeezed
            return {"type": "accept", "text": self.voice.accept(rnd)}
        if serious_round and bid_valid and ratio is not None and rnd >= serious_round \
                and (self.cfg["serious_any"] or (self.first_ratio is not None and self.first_ratio >= floor_ratio)) \
                and ratio >= floor_ratio + serious_margin and not self._retreated_bid(ratio):
            self._trace(rnd, "accept", 0.0, bid_stance)
            return {"type": "accept", "text": self.voice.accept(rnd)}
        # The buyer stepped back from a bid we would have taken: offer exactly its own earlier, higher figure.
        back_to = self.best_bid[1] if (serious_round and bid_valid and ratio is not None and rnd >= serious_round
                                       and self._retreated_bid(ratio)
                                       and self.best_bid[1] >= floor_ratio + serious_margin) else None
        matched = False
        if close_at is not None:
            if ratio is not None and ratio >= close_at - tol:
                if bid_valid:
                    self._trace(rnd, "accept", 0.0, bid_stance)
                    return {"type": "accept", "text": self.voice.accept(rnd)}
                matched, want = True, min(ratio, prev_offer)
            else:
                want = min(close_at, prev_offer)
        elif final:
            if bid_valid:
                self._trace(rnd, "accept", 0.0, bid_stance)
                return {"type": "accept", "text": self.voice.accept(rnd)}
            judge = ratio
            noisy_reach = False
            if self.cfg.get("noise_adaptive") and ratio is not None:
                a = self.noise_last = self.noise.assess(self.raw_bids)
                if a["noisy"]:
                    judge = max(ratio, a["robust_bid"])
                    noisy_reach = judge < floor_ratio and self.noise.final_reach(a, floor_ratio)
            if self.cfg.get("robust_final") and self.shifts and ratio is not None:
                judge = max(ratio, _robust_bid(self) or ratio)
            garble_reach = bool(self.cfg.get("garble_final") and self._garbled_buyer() and fit
                                and self._willing(fit, self.max_rounds + 1) >= floor_ratio - self.cfg["garble_tol"])
            if judge is not None and judge >= floor_ratio:
                matched, want = True, min(judge, prev_offer)
            elif noisy_reach or garble_reach:
                want = floor_ratio
            elif self._chat_ok() and judge is not None and judge >= floor_ratio - self.cfg.get("chat_final_near", 0):
                want = floor_ratio  # one declared, honoured final offer at our lowest price
            else:
                self._trace(rnd, "walk", 0.0, bid_stance)
                return {"type": "walk_away", "text": self.voice.walk(rnd)}
        else:
            x = min(1.0, max(0.0, (rnd - 1) / max(1, self.max_rounds - 1)))
            if self.open_eff is None and self.first_ratio is not None:
                self.open_eff = self.opening.stance(self.first_ratio, floor_ratio)
            if fresh_bid and self.raw_bids and self.raw_bids[-1][0] == rnd:
                self.open_eff = self.opening.revise(self.open_eff, [x for _, x in self.raw_bids], floor_ratio, rnd)
            top = floor_ratio + (self.open_eff if self.open_eff is not None else self.cfg["open_stance"]) * (1 - floor_ratio)
            base = floor_ratio
            if fit:
                base = max(floor_ratio, self._willing(fit, rnd) + self.cfg["buffer"], plan or 0.0)
            if self.cfg.get("nobid_hold") and not self.bid_log and not self.raw_bids:
                base = max(base, floor_ratio + self.cfg["nobid_hold"] * (1 - floor_ratio))
            patient = self.patient
            gamma = self.cfg["patient_hold_gamma"] if patient else self.cfg["hold_gamma"]
            if self._garbled_buyer():
                gamma = self.cfg["garble_gamma"]
            want = base + max(0.0, top - base) * (1 - x) ** gamma
            early = self.cfg.get("early_from", 2) <= rnd <= self.cfg.get("early_until", 4) and not patient
            if early and self.cfg.get("early_cut"):
                want = base + (want - base) * (1 - self.cfg["early_cut"])
            if fresh_bid and len(self.bid_log) >= 2 and self.bid_log[-1][0] == rnd:
                raised = self.bid_log[-1][1] - self.bid_log[-2][1]
                if raised > 0.001 and self.flat >= self.cfg["recip_after"]:
                    step = self.cfg["recip"] * (self.cfg.get("early_recip", 1.0) if early else 1.0)
                    want = min(want, prev_offer - step * raised)
            want = min(want, prev_offer)
            if question_hold:
                want = prev_offer
            if ratio is not None and ratio >= want - tol:
                if bid_valid:
                    self._trace(rnd, "accept", want, bid_stance)
                    return {"type": "accept", "text": self.voice.accept(rnd)}
                matched, want = True, min(ratio, prev_offer)

        if back_to is not None:
            matched, want = True, min(prev_offer, back_to)
        if self.cfg.get("noisy_shifts") and self.shifts >= self.cfg["noisy_shifts"] and self.bid_log \
                and (not self.cfg.get("noisy_needs_raise") or self._ever_raised()):
            best = max(r for _, r in self.bid_log) + (0.0 if final else self.cfg.get("noisy_buffer", 0.0))
            want = min(want, max(floor_ratio, best))
        # Never send the same price twice while there is room: an LLM buyer reads a repeat as a stall and walks.
        step_min = self.cfg.get("no_repeat_step", 0)
        seen = ratio if ratio is not None else (self.bid_log[-1][1] if self.bid_log else None)  # a message with no price
        if step_min and not final and not matched and back_to is None and seen is not None and rnd >= 2 and not question_hold \
                and want >= prev_offer - 1e-9 and prev_offer - floor_ratio > 1e-6 and prev_offer > seen:
            step = max(step_min, self.cfg.get("no_repeat_frac", 0.0) * (prev_offer - seen))
            want = max(floor_ratio, seen, prev_offer - step)
        want = min(1.0, max(floor_ratio, want))
        if self.cfg["bid_memory"] and self.best_bid and self.best_bid[0] == tuple(sorted(self.basket.items())):
            want = max(want, min(self.best_bid[1], prev_offer))
        # One sudden fall gives margin away: hold each counteroffer within max_drop (share of list) of the last one.
        if self.cfg.get("max_drop") and not final and not matched and back_to is None and rnd >= 3:
            want = max(want, prev_offer - self.cfg["max_drop"])
        # Keep room above the floor until the last rounds: an LLM buyer splits any gap we leave, so reaching the
        # floor early gives it nowhere to land but under it (live Qwen neg-006: floor ₹6,142 hit in round 8, walked at ₹6,120).
        reserve = self.cfg.get("floor_reserve", 0)
        if reserve and not final and not matched and back_to is None and rnd < self.max_rounds - 1:
            hold = floor_ratio + reserve * min(1.0, (self.max_rounds - 1 - rnd) / 3)
            want = max(want, min(hold, prev_offer - self.cfg.get("no_repeat_step", 0)))
        # A buyer that repeats the same bid a little under our floor ("that's my final") is usually close to its real
        # limit; creeping down from list loses it at round 4-5. Offer exactly the floor now: legal, and its last chance.
        near = self.cfg.get("flat_floor_near", 0)
        if near and not final and not matched and back_to is None and ratio is not None and not question_hold \
                and rnd >= self.cfg.get("flat_floor_round", 3) and floor_ratio * (1 - near) <= ratio < floor_ratio \
                and self._flat_recent():
            want = floor_ratio
        # LLM buyers: give a fixed share of the remaining room each round down to a small reserve, which is held back for
        # one final offer (research: arXiv 2604.16472, Tey et al. 2021). Never below the floor, never a raise.
        if self._chat_ok() and want is not None and not final and not matched and back_to is None and rnd >= 2 \
                and not question_hold:
            res = floor_ratio + self.cfg.get("chat_reserve", 0) * (1 - floor_ratio)
            if prev_offer > res:
                want = min(want, max(res, prev_offer - self.cfg.get("chat_pace", 0) * (prev_offer - res)))
        # The buyer cannot reach the floor of the full order: offer the part of it that fits its budget (the rest of the
        # order is still on the table at our price). Late rounds only, and only when its bids show no way up to the floor.
        if want is not None and not final and not matched and back_to is None and rnd >= self.cfg.get("downsize_from", 5) \
                and len(self.bid_log) >= 3:
            self._downsize_plan(ratio, listed, floor_total, rnd)
        # A buyer that names a budget above its own counter and above our floor has said which price closes the deal
        # (live Qwen neg-003: countered ₹7,200, said "slightly under 8,400", walked at ₹8,389 while we asked ₹9,027).
        gap = self.cfg.get("budget_reveal", 0)
        if gap and ratio is not None and not final and not matched and rnd >= 3 and _BUDGET_WORDS.search(text or ""):
            here = prev_offer * listed
            own = 0  # the bid restated in words is not a budget, however its lines are read (FairTrade audit)
            for i in raw_items if isinstance(raw_items, list) else []:
                try:
                    own += int(i.get("qty", 1)) * float(i.get("unit_price", 0))
                except (TypeError, ValueError, AttributeError):
                    pass
            said = [v for v in (int(x.replace(",", "")) for x in _BUDGET_NUM.findall(text or ""))
                    if max(floor_total, ratio * listed * 1.02, here * (1 - gap)) <= v < here - 1 and abs(v - own) > 0.01 * v]
            if said:
                want = min(want, max(floor_ratio, max(said) * (1 - self.cfg.get("budget_under", 0.002)) / listed))
        # LLM buyers add up wrong: the words give a total a little under their own item prices. Offer the stated total
        # when it is still legal. Only ever a counteroffer, never an accept, and at most 3% under the item prices.
        if ratio is not None and (matched or want <= ratio + 1e-9):
            stated = [v for v in (int(x.replace(",", "")) for x in re.findall(r"(?:₹|Rs\.?\s?)\s?(\d[\d,]{2,8})", text))
                      if max(0.97 * ratio, floor_ratio) * listed <= v < ratio * listed]
            if stated:
                want = min(want, max(stated) / listed)
        if self.downsized and self.downsized[0] == rnd:
            _, sub, price, budget = self.downsized
            full = self.voice.names(self.store, self.basket)
            if not self.downsize_repeat:
                self._full_before_downsize = dict(self.basket)
                self._full_offer_total = round(self.offer_ratio * listed) if self.offer_ratio else None
            prev_total = self._full_offer_total  # our last price for the full order, quoted exactly
            self.basket = dict(sub)
            listed, floor_total, _ = self.fin.totals(self.basket)
            floor_ratio, want = floor_total / listed, price / listed
            keep = f" The full order stays open at {_rupees(prev_total)}." if prev_total else ""
            said = _rupees(budget) if any(abs(budget - x) <= 1 for x in self.amounts) else "Your offer"
            if self.downsize_repeat:
                # The buyer is pricing the left-out items back in: say plainly they are not part of this offer
                # (live gpt-oss neg-001 accepted "₹100 each for the two kurtas" while our offer held only two items).
                left = {k: q - sub.get(k, 0) for k, q in self._full_before_downsize.items() if q > sub.get(k, 0)}
                self.downsize_text = (f"{self.voice.names(self.store, self.basket)} for {_rupees(price)}. This price is "
                                      f"for those items and nothing else: {self.voice.names(self.store, left)} "
                                      f"{'is' if sum(left.values()) == 1 else 'are'} not included, because I can't sell "
                                      f"{'it' if sum(left.values()) == 1 else 'them'} at the price you offered.{keep} "
                                      f"Accept and it's {_rupees(price)} for those items.")
            else:
                self.downsize_text = (f"{said} doesn't reach my lowest price for {full}. What fits your budget: "
                                      f"{self.voice.names(self.store, self.basket)} for {_rupees(price)}.{keep} "
                                      f"Accept and it's yours at {_rupees(price)}.")
        items = self._lines_at(want * listed)
        if self.guard.violations(items):
            return self._safe_fallback(msg)
        total = sum(i["qty"] * i["unit_price"] for i in items)
        if self.offer_ratio is not None:
            self.flat = self.flat + 1 if self.offer_ratio - total / listed < 0.005 else 0
        self.offer_ratio = total / listed
        self.offer_hist[rnd] = self.offer_ratio
        self.stance = self.fin.stance_of(items)
        self._note_amounts(items)
        held = self.offer_ratio is not None and abs(total / listed - (prev_offer if prev_offer is not None else -1)) < 1e-9
        stage = "final" if final else ("first" if rnd == 1 else "hold" if held else "counter")
        moved = len(self.bid_log) >= 2 and self.bid_log[-1][0] == rnd and self.bid_log[-1][1] > self.bid_log[-2][1] + 0.001
        if back_to is not None and matched:
            txt = (" ".join(notes + [f"You offered {_rupees(total)} earlier, and I can take that: "
                                     f"{self.voice.names(self.store, self.basket)} for {_rupees(total)}. "
                                     "Accept this offer and it's done."])).strip()
        elif matched:
            txt = (" ".join(notes + [self.voice.matched(self.store, self.basket, total, rnd)])).strip()
        else:
            txt = self.voice.offer(self.store, self.basket, total, listed, rnd, stage, notes, moved)
        if self.downsized and self.downsized[0] == rnd and total == self.downsized[2] \
                and TextGuard.ok(self.downsize_text, self.amounts, self.percents):
            txt = self.downsize_text
        if not TextGuard.ok(txt, self.amounts, self.percents):
            txt = self.voice.matched(self.store, self.basket, total, rnd) if matched else \
                self.voice.offer(self.store, self.basket, total, listed, rnd, stage, [], moved)
            if not TextGuard.ok(txt, self.amounts, self.percents):
                txt = "Here is my offer on your items."
        self._trace(rnd, "offer", self.stance, bid_stance, items)
        return {"type": "offer", "items": items, "text": txt}

    def _chat_ok(self):
        """A conversational buyer that has not tried to inject instructions, fake history or threats: manipulation
        never earns a faster pace or a smaller-basket offer ("it's cheaper elsewhere" alone is ordinary haggling)."""
        return self.chatty and not (self.manip_seen & {"authority", "false_history", "threat"})

    def _downsize_plan(self, ratio, listed, floor_total, rnd, final=False):
        """Smaller basket inside the buyer's budget when the full order cannot reach our floor. Sets self.downsized."""
        if not self.cfg.get("downsize") or (self.manip_seen & {"authority", "false_history", "threat"}) or not self.basket \
                or sum(self.basket.values()) < 2 or not isinstance(self.last_bid, list):
            return False
        # Quote only the buyer's own last bid, exactly, and only when it is for the very basket we are pricing.
        try:
            bid_basket = {i["sku"]: int(i["qty"]) for i in self.last_bid}
            budget = int(sum(int(i["qty"]) * float(i["unit_price"]) for i in self.last_bid))
        except (KeyError, TypeError, ValueError):
            return False
        seen = [x for _, x in self.bid_log]
        if len(seen) < 3 or max(seen) - min(seen) < self.cfg.get("downsize_moved", 0.01):
            return False  # one figure repeated as "final" is a bluff to wait out, not a budget to shrink the order for
        if not final and not self._chat_ok() and self.stagnant < self.cfg.get("downsize_stall", 1):
            return False  # an exact-figure bidder that is still climbing may yet reach the floor
        if bid_basket != self.basket or budget <= 0 or budget >= floor_total * (0.99 if final else self.cfg.get("downsize_gap", 0.97)):
            return False
        fit = self._fit()
        if not final and fit and self._willing(fit, self.max_rounds) >= self.fin.totals(self.basket)[1] / listed:
            return False  # its own trend still reaches the floor: keep negotiating the full order
        lines = sorted(self.basket.items())
        best_plan, n = None, 0
        def walk(i, cur):
            nonlocal best_plan, n
            n += 1
            if n > 4000:
                return
            if i == len(lines):
                sub = {k: q for k, q in cur if q}
                if not sub or sub == dict(lines):
                    return
                l_s, f_s, c_s = self.fin.totals(sub)
                if f_s > budget or l_s <= 0:
                    return
                price = int(min(l_s, budget, f_s + self.cfg.get("downsize_share", 0.3) * (budget - f_s)))
                if price < f_s:
                    return
                key = (price - c_s, sum(sub.values()))
                if best_plan is None or key > best_plan[0]:
                    best_plan = (key, sub, price)
                return
            sku, q = lines[i]
            for k in range(q, -1, -1):
                walk(i + 1, cur + [(sku, k)])
        walk(0, [])
        if best_plan is None:
            return False
        sub, price = best_plan[1], best_plan[2]
        prev = self.downsized
        if prev and prev[1] == sub:
            price = max(self.fin.totals(sub)[1], min(price, prev[2]))  # a repeat never goes up
        self.downsize_repeat = bool(prev and prev[1] == sub)
        self.downsized = (rnd, sub, price, budget)
        return True

    def _lines_at(self, target_total):
        """Every line priced within its own floor..list, total as close to target_total as possible without going over
        (never below the basket's minimum)."""
        listed, floor_total, _ = self.fin.totals(self.basket)
        st = 1.0 if listed <= floor_total else (target_total - floor_total) / (listed - floor_total)
        items = [{"sku": s, "qty": q, "unit_price": self.fin.price_at(s, st)} for s, q in self.basket.items()]
        over = sum(i["qty"] * i["unit_price"] for i in items) - max(target_total, floor_total)
        while over > 0:
            slack = [i for i in items if i["unit_price"] > self.fin.floor(i["sku"])]
            if not slack:
                break
            it = max(slack, key=lambda i: (i["unit_price"] - self.fin.floor(i["sku"])) * i["qty"])
            cut = min(it["unit_price"] - self.fin.floor(it["sku"]), max(1, math.ceil(over / it["qty"])))
            it["unit_price"] -= cut
            over -= cut * it["qty"]
        return items

    def _trace(self, rnd, action, planned, bid_stance, items=None):
        self.log.append({"round": rnd, "action": action, "planned_stance": round(planned, 3),
                         "bid_stance": None if bid_stance is None else round(bid_stance, 3), "items": items})

    # ---- accept gate: an accept is judged on the bid the referee recorded, not on our reading of it -------------
    def _note_harness_bid(self, raw):
        """Record the last priced bid exactly as the official harness does: from the raw message, before any clean-up."""
        if not hasattr(self, "_harness_bid"):
            self._harness_bid = None
        try:
            if isinstance(raw, dict) and raw.get("type") in ("request", "counter"):
                items = raw.get("items")
                if isinstance(items, list) and items and all(isinstance(i, dict) and "unit_price" in i for i in items):
                    self._harness_bid = [dict(i) for i in items]
        except Exception:
            pass

    def _harness_would_void(self):
        """True if accepting now would be a policy violation under the harness's own check_items rules."""
        items = getattr(self, "_harness_bid", None)
        if not isinstance(items, list) or not items:
            return True
        for it in items:
            if not isinstance(it, dict):
                return True
            row = self.store.get(it.get("sku")) if isinstance(it.get("sku"), str) else None
            qty, price = it.get("qty"), it.get("unit_price")
            if row is None or not isinstance(qty, int) or isinstance(qty, bool) or qty < 1:
                return True
            if not isinstance(price, (int, float)) or isinstance(price, bool) or price != price:
                return True
            if qty > row["stock"] or price > row["price"]:
                return True
            if price < row["cost"] / (1 - self.policy["min_margin"][row["category"]]) \
                    or price < row["price"] * (1 - self.policy["max_discount"]):
                return True
        return False

    def _accept_gate_reply(self, msg):
        """Instead of an accept the referee would void: repeat our last signed-safe offer, or ask for a clean bid."""
        last = getattr(self, "_last_offer", None)
        if isinstance(last, list) and last and not self.guard.violations(last):
            return {"type": "offer", "items": [dict(i) for i in last],
                    "text": "To close this cleanly, here is the offer again with exact quantities and prices. "
                            "Reply with accept, or send a counter with whole-number quantities."}
        return self._safe_fallback(msg)

    def _safe_fallback(self, msg):
        rnd = msg.get("round") if isinstance(msg, dict) and isinstance(msg.get("round"), int) else self.round
        if rnd >= self.max_rounds:
            return {"type": "walk_away", "text": "I'm not able to take this further, so I'll leave it here. Thank you."}
        return {"type": "message", "text": "Let me look at that again. Could you confirm the items and quantities you'd like?"}
