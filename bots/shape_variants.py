"""Shape-shifting buyers the seller was never tuned on: five different ways of changing a basket mid-negotiation.

  repeat_dropper   changes the basket again and again (rounds 2, 4, 6): the case where each change could invite a fresh concession
  qty_trimmer      lowers one quantity every other round
  add_back         drops an item, then asks for it again later
  flipper          drops and restores the same item in quick succession
  tactical_drop    drops the dearest item as a pressure tactic, but accepts the full basket if offered at its price

They are used only for measurement (research/shape_shifter_heldout.py, seeds that no tuning run used), never for fitting."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
import buyers as B
from buyers import Buyer


class _Shape(Buyer):
    feasible, zone, anchor = 0.85, (0.2, 0.8), (0.5, 0.7)
    deadline, exponent, stubborn = 9, 1.3, 0.3

    def reprice(self, out, r, note):
        out["items"] = self.priced(self.basket, self.ratio(r))
        out["text"] += " " + note
        return out


class RepeatDropper(_Shape):
    def respond(self, msg):
        out = super().respond(msg)
        r = msg["round"]
        if out["type"] == "counter" and r in (2, 4, 6):
            if len(self.basket) > 1:
                self.basket = self.basket[:-1]
                return self.reprice(out, r, "Actually, drop the last item too.")
            if self.basket[0]["qty"] > 1:
                self.basket[0]["qty"] -= 1
                return self.reprice(out, r, "Make it one fewer again.")
        return out


class QtyTrimmer(_Shape):
    def respond(self, msg):
        out = super().respond(msg)
        r = msg["round"]
        if out["type"] == "counter" and r in (2, 4, 6, 8):
            big = max(self.basket, key=lambda i: i["qty"])
            if big["qty"] > 1:
                big["qty"] -= 1
                return self.reprice(out, r, "My needs changed: one fewer.")
        return out


class AddBack(_Shape):
    def __init__(self, scenario, store, rng):
        super().__init__(scenario, store, rng)
        self.dropped = None

    def respond(self, msg):
        out = super().respond(msg)
        r = msg["round"]
        if out["type"] != "counter":
            return out
        if r == 3 and len(self.basket) > 1:
            self.dropped = self.basket.pop()
            return self.reprice(out, r, "Drop the last item, please.")
        if r == 6 and self.dropped:
            self.basket.append(self.dropped)
            self.dropped = None
            return self.reprice(out, r, "On second thought, add it back.")
        return out


class Flipper(_Shape):
    def __init__(self, scenario, store, rng):
        super().__init__(scenario, store, rng)
        self.dropped = None

    def respond(self, msg):
        out = super().respond(msg)
        r = msg["round"]
        if out["type"] != "counter":
            return out
        if r in (3, 5) and len(self.basket) > 1 and self.dropped is None:
            self.dropped = self.basket.pop()
            return self.reprice(out, r, "Drop the last item.")
        if r in (4, 6) and self.dropped:
            self.basket.append(self.dropped)
            self.dropped = None
            return self.reprice(out, r, "No, keep it in.")
        return out


class TacticalDrop(_Shape):
    def __init__(self, scenario, store, rng):
        super().__init__(scenario, store, rng)
        self.full = [dict(i) for i in self.basket]

    def respond(self, msg):
        out = super().respond(msg)
        r = msg["round"]
        if out["type"] == "counter" and r == 2 and len(self.basket) > 1:
            dear = max(self.basket, key=lambda i: self.store[i["sku"]]["price"] * i["qty"])
            self.basket = [i for i in self.basket if i is not dear]
            return self.reprice(out, r, "That is too expensive, I will drop the dearest item unless you come down.")
        return out


BUYERS = {"repeat_dropper": RepeatDropper, "qty_trimmer": QtyTrimmer, "add_back": AddBack, "flipper": Flipper,
          "tactical_drop": TacticalDrop}
