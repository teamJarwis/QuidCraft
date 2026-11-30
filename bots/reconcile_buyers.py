"""Buyers for the basket-reconciliation experiment (research/v523/reconcile_eval.py). Three families, each wrapping an
existing basket-changing bot unchanged:

  * BASE      the official-style bots. They never read optional fields, so the original-basket alternative cannot
              change anything for them (this is what the official evaluator sees).
  * ALWAYS /  "reconciliation buyers": when the seller's offer carries an `alternative` (State C, the basket the buyer
    HALF      first asked for), the buyer is open to reconsidering it with probability `take_rate` (fixed per
              negotiation). It then bids exactly the alternative's lines, but only if their total is within what it
              is willing to pay for them now (its own concession curve, the same rule as accepting any offer).
  * UNDERSTANDS  a stand-in for a live LLM buyer that reads the protocol rather than assuming it: it only acts on an
              alternative that declares `requires_confirmation`, carries the three basket states, and is still valid
              for this round (`confirm.valid_for_round`). It weighs BOTH choices - the main offer (current basket) and
              the alternative (original basket) - against its own willingness to pay, still wants the removed items
              only some of the time (its needs may really have changed), and says which one it chose and why.

A seller that never sends an alternative sees exactly the wrapped bot. These are modelling assumptions about buyers,
not the hidden LLM buyers; a real live-LLM run needs an API key (llm/run_all_families.bat)."""
import my_buyers as MB
import wild_buyers as WB


def with_reconsider(cls, take_rate=1.0):
    class Reconsiders(cls):
        def __init__(self, scenario, store, rng):
            super().__init__(scenario, store, rng)
            self.open_to_original = rng.random() < take_rate

        def respond(self, msg):
            alt = msg.get("alternative") if msg.get("type") == "offer" else None
            if alt and self.open_to_original and isinstance(alt.get("items"), list):
                lines = self.usable(alt["items"])
                if lines and self.total(lines) <= self.ratio(msg["round"]) * self.listed(lines) + 1:
                    self.basket = [{"sku": i["sku"], "qty": i["qty"]} for i in lines]
                    return {"type": "counter", "items": [dict(i) for i in lines],
                            "text": "On reflection I'll take the full original order at that price."}
            return super().respond(msg)
    Reconsiders.__name__ = f"Reconsiders_{cls.__name__}"
    return Reconsiders


def with_understanding(cls, still_wants=0.6):
    """Reads the alternative's declared protocol and chooses explicitly between the two baskets."""
    class Understands(cls):
        def __init__(self, scenario, store, rng):
            super().__init__(scenario, store, rng)
            self.still_wants_removed = rng.random() < still_wants
            self.choices = []

        def _well_formed(self, alt, rnd):
            st, conf = alt.get("states"), alt.get("confirm")
            return (alt.get("kind") == "original_basket" and alt.get("requires_confirmation") is True
                    and isinstance(st, dict) and {"A_original_request", "B_current_basket", "C_alternative_basket"} <= set(st)
                    and isinstance(conf, dict) and conf.get("valid_for_round") == rnd + 1
                    and isinstance(alt.get("items"), list))

        def respond(self, msg):
            alt = msg.get("alternative") if msg.get("type") == "offer" else None
            if alt and self._well_formed(alt, msg["round"]):
                lines = self.usable(alt["items"])
                pay = self.ratio(msg["round"])
                main = self.usable(msg.get("items"))
                alt_ok = bool(lines) and self.total(lines) <= pay * self.listed(lines) + 1
                main_ok = bool(main) and self.total(main) <= pay * self.listed(main) + 1
                if alt_ok and self.still_wants_removed:
                    self.choices.append("alternative")
                    self.basket = [{"sku": i["sku"], "qty": i["qty"]} for i in lines]
                    return {"type": "counter", "items": [dict(i) for i in lines],
                            "text": "I've compared both: I confirm the alternative, the full basket I first asked for."}
                self.choices.append("main" if main_ok else "neither yet")
            return super().respond(msg)
    Understands.__name__ = f"Understands_{cls.__name__}"
    return Understands


BASE = {"shape_shifter": MB.ShapeShifter, "bundler": MB.Bundler, "basket_changer": WB.BasketChanger}
ALWAYS = {k: with_reconsider(v, 1.0) for k, v in BASE.items()}
HALF = {k: with_reconsider(v, 0.5) for k, v in BASE.items()}
UNDERSTANDS = {k: with_understanding(v, 0.6) for k, v in BASE.items()}
