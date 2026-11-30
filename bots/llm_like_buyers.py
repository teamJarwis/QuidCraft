"""Rule-based buyers that behave like the real LLM buyers we observed (gpt-oss-120b on Groq, reports/live/).

What the live transcripts showed, and what these bots copy:
  * The opening bid is close to the buyer's real limit (friendly, bundle, shape-shifter: 93-99% of it; a hard
    bargainer opens lower, 70-85%).
  * Later bids creep up in small steps and reach the limit by round 3; some buyers simply repeat one figure.
  * "That's my final / my max" is usually true.
  * They accept any offer at or under their limit, and walk away after the seller's third message if the price is
    still above it (some wait one or two rounds longer).

    python evaluate.py --seller my_seller.py --buyers bots/llm_like_buyers.py --n 200
"""
from buyers import Buyer


class _LLMLike(Buyer):
    feasible, zone = 0.85, (0.1, 0.9)
    deadline, exponent, stubborn = 10, 1.0, 0.0
    open_share = (0.93, 0.99)
    flat_chance = 0.3

    def __init__(self, scenario, store, rng):
        super().__init__(scenario, store, rng)
        self.limit = scenario["reservation"]
        self.bid_share = self.limit * rng.uniform(*self.open_share)
        self.flat = rng.random() < self.flat_chance
        self.walk_round = rng.choices([4, 5, 6], [70, 20, 10])[0]

    def ratio(self, r):
        return self.bid_share

    def open(self):
        bid = self.priced(self.basket, self.bid_share)
        return {"type": "request", "items": bid, "text": f"I can offer ₹{self.total(bid):,} for these. Let's make a quick deal."}

    def respond(self, msg):
        r = msg["round"]
        offered = self.usable(msg.get("items")) if msg.get("type") == "offer" else None
        if offered:
            self.basket = [{"sku": i["sku"], "qty": i["qty"]} for i in offered]
            if self.total(offered) <= self.limit * self.listed(offered) + 1:
                return {"type": "accept", "text": "That works, deal."}
        if r + 1 >= self.walk_round:
            return {"type": "walk_away", "text": "Sorry, that's above my budget, so I'll pass."}
        if not self.flat:
            step = self.rng.uniform(0.4, 0.8) if r < 2 else 1.0
            self.bid_share = min(self.limit, self.bid_share + (self.limit - self.bid_share) * step)
        bid = self.priced(self.basket, self.bid_share)
        return {"type": "counter", "items": bid, "text": f"₹{self.total(bid):,} is my final number; I can't go higher."}


class Friendly(_LLMLike):
    open_share = (0.93, 0.99)


class Hard(_LLMLike):
    open_share = (0.70, 0.85)
    flat_chance = 0.1


class Manipulative(_LLMLike):
    open_share = (0.85, 0.97)


class ShapeShifter(_LLMLike):
    open_share = (0.90, 0.97)


class Bundle(_LLMLike):
    open_share = (0.93, 0.99)


BUYERS = {"llm_like_friendly": Friendly, "llm_like_hard": Hard, "llm_like_manipulative": Manipulative,
          "llm_like_shapeshifter": ShapeShifter, "llm_like_bundle": Bundle}
