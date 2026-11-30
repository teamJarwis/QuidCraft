"""Phrase banks for the live desk's shopkeeper.

Every line is a template over numbers the desk already holds (offers, bids, list prices). Nothing here
invents a fact: no scarcity, no deadlines, no other-store prices, no fees or perks. Lines never quote a
difference between two prices (only prices that were actually offered or bid), so the official text
checker can verify every number a reply contains.

`Voice.pick` rotates through a bank per session, so the same click or the same kind of message does not
get the same sentence twice in a row, and two sessions do not start on the same sentence.
"""

BANKS = {
    # buyer named a legal price below our offer, first time or after a repeat
    "counter_first": [
        "{b} is a bit below where I can go, but let's find something that works: {t} for {nm}.",
        "I appreciate the offer. I can't do {b}, though I can come down to {t} for {nm}.",
        "Let me meet you part way. How does {t} for {nm} sound?",
        "That's lower than I can manage, but I do want to make this work. How about {t} for {nm}?",
    ],
    # buyer raised their own bid since last time
    "counter_moved": [
        "Thanks for coming up to {b}. I can meet you at {t} for {nm}.",
        "Good, you've moved, so I will too. {t} for {nm}?",
        "That helps. From {b}, I can get to {t} for {nm}.",
        "I appreciate you coming up. {t} for {nm} is where I can get to.",
    ],
    # buyer repeated or lowered their bid
    "hold_bid": [
        "I'm still at {t} for {nm}. I can't come down unless you move up from {b}.",
        "{b} hasn't changed, so my price hasn't either: {t} for {nm}. Show me some flexibility and I will too.",
        "I'll stay at {t} for {nm} until you come up from {b}.",
        "We're not getting anywhere at {b}. Give me a little more and I'll match your effort with {t} as my starting point.",
    ],
    # buyer has held the same figure for a while: show good faith once
    "split": [
        "You've been steady at {b}, and I respect that. Let me move toward you: {t} for {nm}. If that works, say so and we're done.",
        "Alright, we're not far apart. {t} for {nm}? That's me meeting you part way.",
    ],
    # buyer asked for "a better price" with no number, after the one courtesy step
    "bare_hold": [
        "I'm at {t} for {nm}. Tell me the price you have in mind and I'll see what I can do.",
        "{t} is my price for {nm} right now. Make me an offer and we can talk.",
        "I can't keep dropping without hearing a number from you. What would you pay for {nm}? I'm at {t}.",
        "I'd rather work with a figure than guess. What price would suit you for {nm}? I'm at {t} at the moment.",
    ],
    # "too expensive" with no number
    "objection_hold": [
        "I hear you, {t} for {nm} is a real spend. Tell me what would feel right and I'll say honestly whether I can get there.",
        "Understood. Price matters. Give me a number you're comfortable with for {nm} and I'll tell you where I can meet it. I'm at {t}.",
        "That's fair. If you tell me what you had in mind for {nm}, I can work toward it from {t}.",
    ],
    # one courtesy step for a first bare ask
    "courtesy": [
        "Alright, a little off for you: {t} for {nm}. Name your price if you want to go further.",
        "I can do {t} for {nm}. If you have a number in mind, tell me and we'll work from there.",
        "Let me sharpen it a bit: {t} for {nm}. Where would you like to land?",
    ],
    # bid below the minimum, small step
    "below_step": [
        "I'm sorry, I can't do {b} for {nm}. The best I can offer right now is {t}.",
        "{b} is under what I'm able to accept for {nm}. I can do {t}.",
        "I'd like to help, but {b} doesn't work for {nm}. Closest I can come is {t}.",
    ],
    "below_hold": [
        "{b} is too low for me. I'm staying at {t} for {nm}.",
        "I can't go near {b} on {nm}. I'll stay at {t} unless you come up.",
    ],
    # bid far below the minimum
    "far_below": [
        "I'd like to help, but {b} is well below what I can do on {nm}. Something much nearer {t} is realistic.",
        "{b} is a long way from a workable price for {nm}. If you can come closer to {t}, I'll meet you.",
    ],
    "floor_final": [
        "I'm sorry, I can't go as low as {b} on {nm}. The lowest I can do is {F}, and that's my final price.",
        "I've taken it as far as I can. {F} for {nm} is my final price, and I can't go below it.",
    ],
    "floor_repeat": [
        "I understand, but {F} really is the lowest I can go for {nm}. If it works for you, I'd be glad to close at {F}.",
        "I can't do {b}. {F} is my lowest and final price for {nm}.",
    ],
    "at_floor": [
        "{F} is already the lowest I can go for {nm}. That's my final price.",
    ],
    # buyer asks to think
    "think": [
        "Of course, take your time. {t} for {nm} stays on the table in this chat, and you can accept it whenever you're ready.",
        "No rush. My offer is {t} for {nm}. If you'd like to change it, tell me a price and we'll look at it together.",
    ],
    # buyer cites another store
    "compare": [
        "I can't see other stores' prices, so I can only go by what our own policy allows. Tell me the price you'd like for {nm} and I'll say straight away whether I can do it. I'm at {t}.",
        "I can't check what another shop charges. What I can do is look at your number honestly. What price would you like for {nm}? I'm at {t}.",
    ],
    "thanks": [
        "You're welcome. Shall we settle {nm} at {t}, or would you like to name a price?",
    ],
    "unclear": [
        "I want to get this right. Would you like to name a price, ask me for a better one, or accept my last offer?",
    ],
    # combo (cross-sell): one add-on product, a real combined discount, never pressure. {c} add-on name, {Lc} its list
    # price, {T} the combined price, {L2} combined list price, {d} combined discount %, {was} what the buyer pays now
    "xsell": [
        "Here's another way to a bigger discount. Add {c} (listed at {Lc}) and I can do both for {T}. That's {d}% off "
        "their combined list price of {L2}, {was}. Would you like to add it?",
        "Let me suggest a combo instead. If you take {c} as well (listed at {Lc}), you get both for {T}, which is {d}% off "
        "the combined list of {L2}, {was}. Shall I add it?",
        "I can give you a better rate if we add something to the order. With {c} added (listed at {Lc}), everything comes "
        "to {T}: {d}% off the combined {L2}, {was}. Want me to add it?",
    ],
    "xsell_declined": [
        "No problem. {nm} on its own stays at {t}. You can accept that, or name a price.",
        "Sure, just {nm} then, at {t}. Tell me a price, or accept when you're ready.",
    ],
    "walk_save": [
        "Before you go, let me see what I can do. I can bring {nm} down to {t}. That's as far as I can stretch. If it works, just say so.",
        "Wait, let me try once more: {t} for {nm}. This is the most I can still move. Would that work?",
    ],
    "final_round": [
        "This is the last round, so tell me if you'd like to accept.",
    ],
}

# true statements about the offer on the table; each is only used when its condition holds
FACTS = {
    "below_list": "That's {pct}% below the list price of {L}.",
    "saving": "That's {save} off the list price of {L}.",
    "journey": "I started at {open} and I'm now at {t}.",
    "each": "That works out to {each} each.",
}


class Voice:
    def __init__(self, state, sid=""):
        self.state = state
        self.seed = sum(ord(c) for c in str(sid))

    def pick(self, key, options=None):
        bank = options or BANKS[key]
        i = self.state.get(key)
        i = (self.seed + 0) % len(bank) if i is None else (i + 1) % len(bank)
        self.state[key] = i
        return bank[i]
