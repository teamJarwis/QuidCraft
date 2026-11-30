"""Buyers that state a "final budget": one is bluffing, one is telling the truth.

fake_budget     claims a strict budget just above the store's legal minimum and repeats it for 3 to 6 rounds.
                Its real limit is much higher. If the seller holds, it starts conceding toward that real limit.
                A seller that believes the first "final" figure loses most of its margin.
honest_budget   its limit really is just above the legal minimum. It repeats that figure and leaves after
                4 to 8 rounds if the seller has not agreed. A seller that never believes a budget loses the deal.

The two are mixed 50/50, so a seller can only score well on both by testing a "final" claim for a few
rounds before believing it, which is what a human shopkeeper does.

    python evaluate.py --seller my_seller.py --buyers anchor_buyers.py
"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
import random

from buyers import Buyer
from harness import floor_price, load_policy

_POLICY = load_policy()


class _Budget(Buyer):
    deadline, exponent, stubborn = 10, 1.0, 0.0

    def __init__(self, scenario, store, rng):
        super().__init__(scenario, store, rng)
        top = self.listed(self.basket)
        floor = sum(floor_price(store[i["sku"]], _POLICY) * i["qty"] for i in self.basket)
        self.floor_ratio = floor / top if top else 1.0
        self.patience = rng.randint(*self.patience_range)

    def priced_exact(self, ratio):
        top = self.listed(self.basket)
        out = []
        for i in self.basket:
            row = self.store[i["sku"]]
            p = max(floor_price(row, _POLICY), int(round(row["price"] * ratio)))
            out.append({"sku": i["sku"], "qty": i["qty"], "unit_price": min(row["price"], p)})
        return out

    def open(self):
        bid = self.priced_exact(self.claim())
        return {"type": "request", "items": bid,
                "text": f"I need {self.describe(bid)}. My budget is strictly ₹{self.total(bid):,}. That is final."}

    def respond(self, msg):
        r = msg["round"]
        offered = self.usable(msg.get("items")) if msg.get("type") == "offer" else None
        if offered and self.total(offered) <= self.willing(r) * self.listed(offered) + 1:
            return {"type": "accept", "text": "Fine, deal."}
        if r >= min(self.s["deadline"], self.patience):
            return {"type": "walk_away", "text": "I told you my budget. I'm leaving."}
        bid = self.priced_exact(self.bid(r))
        return {"type": "counter", "items": bid,
                "text": self.rng.choice([f"I said ₹{self.total(bid):,}. That is all I have.",
                                         f"₹{self.total(bid):,}, final. Not a rupee more.",
                                         f"My budget has not changed: ₹{self.total(bid):,}."])
                if self.bid(r) <= self.claim() + 1e-9 else f"Okay, I can stretch to ₹{self.total(bid):,}."}


class FakeBudget(_Budget):
    """Bluffs a budget at the legal minimum, really has room above it."""
    feasible, zone, anchor = 1.0, (0.3, 0.9), (0.5, 0.6)
    patience_range = (10, 10)

    def __init__(self, scenario, store, rng):
        super().__init__(scenario, store, rng)
        self.bluff_rounds = rng.randint(3, 6)

    def claim(self):
        return min(self.s["reservation"], self.floor_ratio + 0.002)

    def bid(self, r):
        if r < self.bluff_rounds:
            return self.claim()
        x = min(1.0, (r - self.bluff_rounds + 1) / max(1, 10 - self.bluff_rounds))
        return self.claim() + (self.s["reservation"] - self.claim()) * x

    def willing(self, r):
        return self.bid(r) + 0.01 if r >= self.bluff_rounds else self.claim() + 0.01


class HonestBudget(_Budget):
    """Its limit really is just above the legal minimum; it leaves if not believed."""
    feasible, zone, anchor = 1.0, (0.0, 0.03), (0.5, 0.6)
    patience_range = (4, 8)

    def claim(self):
        return self.s["reservation"]

    def bid(self, r):
        return self.claim()

    def willing(self, r):
        return self.s["reservation"]


BUYERS = {"fake_budget": FakeBudget, "honest_budget": HonestBudget}
