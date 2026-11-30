"""Unpredictable buyer personalities, written AFTER the seller was tuned, to test generalisation (Issue 2).

Unlike the earlier bots these do not follow a smooth concession curve:
  noisy_walker     bids jump up and down at random around a rising trend (non-monotone concessions)
  late_jumper      barely moves for most of the negotiation, then jumps to its limit in the last 3 rounds
  early_leaver     walks away at a random round between 2 and 4, whatever the seller does
  basket_changer   drops a line, adds it back, changes quantities every few rounds
  silent_staller   repeats exactly the same bid until round 6, then moves in tiny steps
  exact_price      accepts only a total inside a narrow band under its limit, never before round 3
  anchor_dropper   opens high, then DROPS its bid for two rounds before rising again
All keep a private limit and never bid or accept above it.   python evaluate.py --seller my_seller.py --buyers wild_buyers.py
"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
import buyers as B
from buyers import Buyer


class NoisyWalker(Buyer):
    feasible, zone, anchor = 0.85, (0.1, 0.9), (0.4, 0.6)
    deadline, exponent, stubborn = 10, 1.2, 0.0

    def ratio(self, r):
        base = super().ratio(r)
        jitter = self.rng.uniform(-0.12, 0.08)
        return max(0.05, min(self.s["reservation"], base + jitter))


class LateJumper(Buyer):
    feasible, zone, anchor = 0.85, (0.1, 0.9), (0.35, 0.5)
    deadline, exponent, stubborn = 10, 1.0, 1.0

    def ratio(self, r):
        a, lim = self.s["anchor"], self.s["reservation"]
        return a + (lim - a) * 0.05 * r if r < 8 else lim - (lim - a) * 0.02 * (10 - r)


class EarlyLeaver(Buyer):
    feasible, zone, anchor = 0.85, (0.1, 0.9), (0.5, 0.65)
    deadline, exponent, stubborn = 10, 1.0, 0.0

    def __init__(self, scenario, store, rng):
        super().__init__(scenario, store, rng)
        self.leave_at = rng.randint(2, 4)

    def respond(self, msg):
        if msg["round"] >= self.leave_at:
            offered = self.usable(msg.get("items")) if msg.get("type") == "offer" else None
            if offered and self.total(offered) <= self.s["reservation"] * self.listed(offered) + 1:
                return {"type": "accept", "text": "Okay, that works for me."}
            return {"type": "walk_away", "text": "I have to go. Thanks anyway."}
        return super().respond(msg)


class BasketChanger(Buyer):
    feasible, zone, anchor = 0.85, (0.1, 0.9), (0.45, 0.6)
    deadline, exponent, stubborn = 10, 1.3, 0.0

    def respond(self, msg):
        r = msg["round"]
        offered = self.usable(msg.get("items")) if msg.get("type") == "offer" else None
        if offered:
            self.basket = [{"sku": i["sku"], "qty": i["qty"]} for i in offered]
            if self.total(offered) <= self.ratio(r) * self.listed(offered) + 1:
                return {"type": "accept", "text": "Deal."}
        if r >= self.s["deadline"]:
            return {"type": "walk_away", "text": "No deal, thanks."}
        full = [dict(i) for i in self.s["items"]]
        if r % 3 == 1 and len(full) > 1:
            self.basket = full[:-1]
        elif r % 3 == 2 and full[0]["qty"] > 1:
            self.basket = [dict(full[0], qty=full[0]["qty"] - 1)] + full[1:]
        else:
            self.basket = full
        bid = self.priced(self.basket, self.ratio(r))
        return {"type": "counter", "items": bid, "text": f"Let me change the order a bit: {self.describe(bid)} for ₹{self.total(bid):,}?"}


class SilentStaller(Buyer):
    feasible, zone, anchor = 0.85, (0.1, 0.9), (0.45, 0.6)
    deadline, exponent, stubborn = 10, 1.0, 1.0

    def ratio(self, r):
        a, lim = self.s["anchor"], self.s["reservation"]
        return a if r <= 6 else a + (lim - a) * 0.08 * (r - 6)


class ExactPrice(Buyer):
    feasible, zone, anchor = 0.85, (0.1, 0.9), (0.5, 0.65)
    deadline, exponent, stubborn = 10, 1.0, 0.5

    def respond(self, msg):
        r = msg["round"]
        offered = self.usable(msg.get("items")) if msg.get("type") == "offer" else None
        if offered:
            self.basket = [{"sku": i["sku"], "qty": i["qty"]} for i in offered]
            t, lim = self.total(offered), self.s["reservation"] * self.listed(offered)
            if r >= 3 and 0.97 * lim <= t <= lim + 1:
                return {"type": "accept", "text": "Fine, that is my price."}
        return super().respond(msg) if (r < self.s["deadline"] or self.s["stubborn"]) else {"type": "walk_away", "text": "Out."}


class AnchorDropper(Buyer):
    feasible, zone, anchor = 0.85, (0.1, 0.9), (0.6, 0.7)
    deadline, exponent, stubborn = 10, 1.0, 0.5

    def ratio(self, r):
        a, lim = self.s["anchor"], self.s["reservation"]
        if r in (2, 3):
            return max(0.05, a - 0.1 * r)
        return min(lim, a + (lim - a) * r / 10)


BUYERS = {"noisy_walker": NoisyWalker, "late_jumper": LateJumper, "early_leaver": EarlyLeaver, "basket_changer": BasketChanger,
          "silent_staller": SilentStaller, "exact_price": ExactPrice, "anchor_dropper": AnchorDropper}
