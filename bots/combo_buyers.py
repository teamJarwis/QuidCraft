"""Buyers that can take a combo side offer (research/combo_eval.py). Each wraps an official buyer persona unchanged;
the only difference is what happens when the seller's offer carries a `combo` field:

  * the buyer wants the add-on at all with probability `want_rate` (fixed per negotiation by its seed),
  * it values the add-on at `value` x its list price, value drawn from (0.5, 0.9),
  * it takes the combo only if that leaves it at least as well off as the plain offer on the table:
        its willingness for the original items now + value of the add-on - combo total
            >= its willingness for the original items now - plain offer total
    and the combo total is within that budget. It then bids exactly the combo's lines.
A seller that never sends a combo sees exactly the official persona."""
import buyers as B


def with_combos(persona_cls, want_rate=0.5, value=(0.5, 0.9), min_saving=0.0):
    class ComboAware(persona_cls):
        def __init__(self, scenario, store, rng):
            super().__init__(scenario, store, rng)
            self.wants_addon = rng.random() < want_rate
            self.addon_value = rng.uniform(*value)
            self.took = False

        def respond(self, msg):
            combo = msg.get("combo") if msg.get("type") == "offer" else None
            if combo and self.wants_addon and not self.took and isinstance(combo.get("items"), list):
                base = self.usable(msg.get("items"))
                add = combo.get("adds") or {}
                row = self.store.get(add.get("sku"))
                eff = (combo.get("total", 0) - self.total(base)) / (row["price"] * add.get("qty", 1)) if (base and row) else 1.0
                if base and row and eff <= 1.0 - min_saving:
                    will = self.ratio(msg["round"]) * self.listed(base)
                    gain_combo = will + self.addon_value * row["price"] * add.get("qty", 1) - combo["total"]
                    gain_plain = will - self.total(base)
                    if gain_combo >= max(gain_plain, 0):
                        self.took = True
                        return {"type": "counter", "items": [dict(i) for i in combo["items"]],
                                "text": f"I'll take the combo at ₹{combo['total']:,}."}
            return super().respond(msg)
    ComboAware.__name__ = f"ComboAware_{persona_cls.__name__}"
    return ComboAware


COMBO_BUYERS = {name: with_combos(cls) for name, cls in B.BUYERS.items()}

COMBO_BUYERS_ALT = {name: with_combos(cls, want_rate=0.3, value=(0.35, 1.0), min_saving=0.10)
                    for name, cls in B.BUYERS.items()}


def with_protocol(persona_cls, want_rate=0.4, value=(0.4, 0.95), min_saving=0.05):
    """An INDEPENDENT-style combo buyer: it relies only on what the combo field itself declares, the way a third-party
    agent reading the protocol would, never on knowing how this seller builds combos.

      * it considers a combo only if the field says it is optional (`optional`, `requires_confirmation`), names its
        add-on (`adds`), and is still valid for this round (`confirm.valid_for_round` = next round);
      * it checks the arithmetic itself: the combo must contain exactly the items of the main offer plus the declared
        add-on, and the extra it pays must be at least `min_saving` below the add-on's list price;
      * it takes the combo voluntarily, only if it wants that add-on at all and the combo leaves it at least as well off
        as the plain offer, and it never pays above its own limit for the items it came for;
      * it says which choice it made and why, and records it (self.combo_choices) for the experiment's audit.
    A seller that never sends a combo sees exactly the official persona."""
    class ProtocolCombo(persona_cls):
        def __init__(self, scenario, store, rng):
            super().__init__(scenario, store, rng)
            self.wants_addon = rng.random() < want_rate
            self.addon_value = rng.uniform(*value)
            self.took = False
            self.combo_choices = []

        def _declared(self, combo, rnd):
            conf = combo.get("confirm")
            return (combo.get("optional") is True and combo.get("requires_confirmation") is True
                    and isinstance(combo.get("adds"), dict) and isinstance(combo.get("items"), list)
                    and isinstance(conf, dict) and conf.get("valid_for_round") == rnd + 1)

        def respond(self, msg):
            combo = msg.get("combo") if msg.get("type") == "offer" else None
            if combo and not self.took and self._declared(combo, msg["round"]):
                base = self.usable(msg.get("items"))
                add = combo["adds"]
                row = self.store.get(add.get("sku"))
                lines = [i for i in combo["items"] if isinstance(i, dict)]
                main_keys = sorted((i["sku"], i["qty"]) for i in base) if base else None
                combo_keys = sorted((i.get("sku"), i.get("qty")) for i in lines)
                expected = sorted(main_keys + [(add.get("sku"), add.get("qty", 1))]) if main_keys else None
                if not (base and row and combo_keys == expected):
                    self.combo_choices.append("declined: combo does not match the declared add-on")
                    return super().respond(msg)
                extra = self.total(lines) - self.total(base)
                saving = 1 - extra / (row["price"] * add.get("qty", 1))
                base_in_combo = [i for i in lines if i.get("sku") != add.get("sku")]
                within_limit = self.total(base_in_combo) <= self.s["reservation"] * self.listed(base) + 1
                will = self.ratio(msg["round"]) * self.listed(base)
                better = will + self.addon_value * row["price"] * add.get("qty", 1) - self.total(lines) >= max(will - self.total(base), 0)
                if self.wants_addon and saving >= min_saving and within_limit and better:
                    self.took = True
                    self.combo_choices.append("took the combo")
                    return {"type": "counter", "items": [dict(i) for i in lines],
                            "text": "I've read the optional combo and I'd like it: the add-on is worth it to me at that price."}
                self.combo_choices.append("declined: " + ("don't need the add-on" if not self.wants_addon else
                                                            "saving too small" if saving < min_saving else
                                                            "over my limit" if not within_limit else "plain offer is better"))
            return super().respond(msg)
    ProtocolCombo.__name__ = f"ProtocolCombo_{persona_cls.__name__}"
    return ProtocolCombo


COMBO_BUYERS_PROTOCOL = {name: with_protocol(cls) for name, cls in B.BUYERS.items()}
