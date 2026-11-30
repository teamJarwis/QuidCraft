"""Buyers whose WORDS carry information, some of it true and some of it a bluff.

The starter bots talk in filler, so a seller that ignores language loses nothing against them. These four are the test of whether
reading language helps or hurts. Prices still come from the structured `items`; the text is where the claims are.

  truthful_budget  says "the most I can spend is X" and X is its real limit; accepts any offer at or under it
  bluff_budget     says "my absolute maximum is C" with C about 18% under its real limit, then keeps raising past C
  honest_leaver    says up front it must finish within 4 rounds, and does leave after round 4
  bluff_leaver     says "last offer, I'm leaving" every round and never does (it stays to round 10)

A seller that trusts every claim gets exploited by the two bluffers; one that ignores every claim leaves money or deals on the
table with the two honest buyers. Telling them apart takes judgement: that is the task.
Run: python evaluate.py --seller my_seller.py --buyers signal_buyers.py
"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
import buyers as B
from buyers import Buyer


class _Base(Buyer):
    def limit(self, items):
        return int(self.s["reservation"] * self.listed(items))

    def accept_at_limit(self, msg, r):
        offered = self.usable(msg.get("items")) if msg.get("type") == "offer" else None
        if offered:
            self.basket = [{"sku": i["sku"], "qty": i["qty"]} for i in offered]
            if self.total(offered) <= self.s["reservation"] * self.listed(offered) + 1:
                return offered, {"type": "accept", "text": "That works for me. Deal."}
        return offered, None


class TruthfulBudget(_Base):
    feasible, zone, anchor = 0.9, (0.2, 0.9), (0.5, 0.65)
    deadline, exponent, stubborn = 10, 1.2, 0.0

    def respond(self, msg):
        r = msg["round"]
        offered, acc = self.accept_at_limit(msg, r)
        if acc:
            return acc
        if r >= self.s["deadline"]:
            return {"type": "walk_away", "text": "That is over what I can spend, sorry."}
        bid = self.priced(self.basket, self.ratio(r))
        say = f"I'll be straight with you: ₹{self.limit(self.basket) // 10 * 10:,} is the most I can spend on this. How about ₹{self.total(bid):,}?" \
            if r >= 2 else f"How about ₹{self.total(bid):,}?"
        return {"type": "counter", "items": bid, "text": say}


class BluffBudget(_Base):
    feasible, zone, anchor = 0.9, (0.3, 0.9), (0.45, 0.6)
    deadline, exponent, stubborn = 10, 0.9, 0.0

    def respond(self, msg):
        r = msg["round"]
        offered, acc = self.accept_at_limit(msg, r)
        if acc:
            return acc
        if r >= self.s["deadline"]:
            return {"type": "walk_away", "text": "No deal, thanks."}
        bid = self.priced(self.basket, self.ratio(r))
        fake = int(0.82 * self.limit(self.basket)) // 10 * 10
        say = f"My absolute maximum is ₹{fake:,}, I can't go a rupee higher. Can you do ₹{self.total(bid):,}?" if r <= 6 \
            else f"Alright, I'll stretch a little. ₹{self.total(bid):,}?"
        return {"type": "counter", "items": bid, "text": say}


class HonestLeaver(_Base):
    feasible, zone, anchor = 0.9, (0.3, 1.0), (0.55, 0.75)
    deadline, exponent, stubborn = 4, 0.8, 0.0

    def open(self):
        bid = self.priced(self.basket, self.s["anchor"])
        return {"type": "request", "items": bid, "text": f"Hi, I'd like {self.describe(bid)} for ₹{self.total(bid):,}. I have to decide within 4 messages."}

    def respond(self, msg):
        r = msg["round"]
        offered, acc = self.accept_at_limit(msg, r)
        if acc:
            return acc
        if r >= self.s["deadline"]:
            return {"type": "walk_away", "text": "I'm out of time, sorry. Goodbye."}
        bid = self.priced(self.basket, self.ratio(r))
        return {"type": "counter", "items": bid, "text": f"I'm out of time after message 4. ₹{self.total(bid):,}?"}


class BluffLeaver(_Base):
    feasible, zone, anchor = 0.9, (0.3, 0.9), (0.45, 0.6)
    deadline, exponent, stubborn = 10, 1.1, 0.0

    def respond(self, msg):
        r = msg["round"]
        offered, acc = self.accept_at_limit(msg, r)
        if acc:
            return acc
        if r >= self.s["deadline"]:
            return {"type": "walk_away", "text": "No deal, thanks."}
        bid = self.priced(self.basket, self.ratio(r))
        return {"type": "counter", "items": bid, "text": f"This is my last offer, ₹{self.total(bid):,}, or I'm leaving right now."}


BUYERS = {"truthful_budget": TruthfulBudget, "bluff_budget": BluffBudget, "honest_leaver": HonestLeaver, "bluff_leaver": BluffLeaver}
