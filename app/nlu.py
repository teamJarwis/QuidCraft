"""Natural-language front end for the live desk. Deterministic, standard library only.

It turns what a human types into structured facts (products, quantities, money, intent). It never
decides a price: every number that reaches the seller engine still goes through PolicyGuard there.
Anything it cannot resolve confidently becomes a clarifying question, not a guess.
"""
import re

NUMBER_WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen twenty".split())}
NUMBER_WORDS.update({"thirty": 30, "forty": 40, "fifty": 50, "dozen": 12, "couple": 2, "pair": 2})
SCALE = {"lakh": 100000, "lakhs": 100000, "lac": 100000, "lacs": 100000, "crore": 10000000, "crores": 10000000, "cr": 10000000, "k": 1000}

# words that name a category of things the store may or may not sell
CATEGORY_WORDS = {
    "footwear": {"shoe", "footwear", "sneaker", "sandal", "slipper", "boot", "flipflop"},
    "apparel": {"cloth", "clothe", "clothing", "apparel", "wear", "outfit", "garment"},
    "electronics": {"electronic", "gadget", "laptop", "computer", "phone", "mobile", "smartphone", "tv", "television", "camera",
                    "tablet", "speaker", "earbud", "earphone", "charger", "console", "monitor", "printer"},
    "accessories": {"accessory", "accessorie"},
    "bags": {"bag", "luggage", "suitcase"},
    "watches": {"watche", "smartwatch"},
}
SYNONYMS = {"tee": "t-shirt", "tshirt": "t-shirt", "tshirts": "t-shirt", "trouser": "pant", "trousers": "pant", "pants": "pant",
            "denim": "jean", "jeans": "jean", "earphone": "headphone", "earphones": "headphone", "headset": "headphone",
            "headsets": "headphone", "rucksack": "backpack", "kurti": "kurta", "wristwatch": "watch", "cap": "cap", "hat": "cap"}
STOP = set("a an the i we you me my our your to for of in on at with and or please can could would will do does is are be it this that "
           "want wanna need like buy purchase get take order give offer price prices cost better best lower cheaper discount deal budget "
           "pay some any these those them one more less than much many how what which have has stock available units unit pieces piece "
           "pairs pair nos no not just also so if ok okay hi hello hey thanks thank yes sure maximum max minimum free delivery shipping "
           "include add show tell about sell selling sale much total all each per rupees rupee rs inr from by up upto around under over "
           "right now new old nice good great cool really very".split())

MONEY_WITH_CURRENCY = re.compile(r"(?:\u20b9|rs\.?|inr)\s*([\d,]+(?:\.\d+)?)\s*(lakhs?|lacs?|crores?|cr|k)?\b", re.I)
MONEY_WITH_SCALE = re.compile(r"(?<![\w.])([\d,]+(?:\.\d+)?)\s*(lakhs?|lacs?|crores?|cr|k)\b", re.I)
MONEY_AFTER_KEYWORD = re.compile(r"\b(?:budget(?: of| is)?|offer|pay|paying|for|at|under|around|upto|up to|within|max(?:imum)?(?: of)?|only|price(?: is)?)\s+([\d,]{3,})(?![\d,]*\s*(?:%|units?|pcs|pieces))", re.I)
PER_UNIT = re.compile(r"^\s*(?:each|apiece|a piece|per\s+(?:unit|piece|pair|item|one))", re.I)
SKU = re.compile(r"\bS\d{3}\b", re.I)
CONNECTOR = re.compile(r"\s*(?:,\s*and\s*|,|&|\band\b|\balso\b|\bplus\b|\bas well as\b)\s*", re.I)
LEADING_NUM = re.compile(r"^\s*(?:i\s+(?:want|need|also want|also need)\s+)?(\d{1,3}|" + "|".join(NUMBER_WORDS) + r")\b", re.I)

ACCEPT = re.compile(r"\b(?:deal|done|agreed?|i accept|accept(?:ed)?(?: it| that| the offer)?|i'?ll take it|i will take it|take it|sounds good|"
                    r"let'?s do it|go ahead|confirm(?: it)?|ok(?:ay)?,? (?:deal|let'?s)|works for me|that works|i'?m in|sold)\b", re.I)
WALK = re.compile(r"\b(?:no thanks|not interested|forget it|walk(?:ing)? away|i'?ll pass|cancel(?: this)?|goodbye|bye|leave it|never ?mind|i'?m out|stop)\b", re.I)
MAX_DISCOUNT_Q = re.compile(r"(?:max(?:imum)?|highest|biggest|most|best|top).{0,25}discount|how much (?:discount|off)|discount.{0,20}(?:can|will|do) you|what discount", re.I)
EXTRAS = re.compile(r"\b(?:free (?:delivery|shipping|gift|warranty|installation|accessor\w+)|delivery|shipping|gift ?wrap|warranty|emi|installments?|"
                    r"cash on delivery|cod|return policy|exchange|install)\b", re.I)
STOCK_Q = re.compile(r"\b(?:in stock|available|availability|how many (?:do you|are there|units)|stock|do you have)\b", re.I)
PRICE_Q = re.compile(r"\b(?:how much|what(?:'s| is) the price|price of|cost of|what does .* cost|list price|mrp)\b", re.I)
BARGAIN = re.compile(r"\b(?:better|lower|less|cheaper|reduce|discount|too (?:expensive|high|much|costly)|bring (?:it )?down|come down|best price|final price|"
                     r"can you do|any (?:discount|offer)|negotiat\w*|bargain|deal on|nothing lower|sharpen|improve)\b", re.I)
GREETING = re.compile(r"^\s*(?:hi|hello|hey|hola|namaste|good (?:morning|afternoon|evening)|yo)\b[\s!.,]*$", re.I)
HELP = re.compile(r"\b(?:help|what can you do|how does this work|who are you|what do you sell|catalogue|catalog|what do you have)\b", re.I)
OBJECTION = re.compile(r"\b(?:too (?:expensive|high|much|costly|pricey)|expensive|pricey|costly|out of (?:my )?budget|can'?t afford|steep)\b", re.I)
COMPARE = re.compile(r"\b(?:cheaper|less|lower|for)\b.{0,25}\b(?:elsewhere|online|amazon|flipkart|myntra|other (?:shop|store|site|seller)s?|"
                     r"competitor|quickkart|market)\b|\bprice[- ]?match\b|\bmatch (?:it|that|their|the price)\b|\bother (?:shop|store|site|seller)s?\b", re.I)
THINK = re.compile(r"\b(?:let me think|think about it|maybe later|i'?ll (?:think|come back|check|decide)|need (?:some )?time|"
                   r"not sure yet|discuss with|ask my)\b", re.I)
WHY = re.compile(r"\b(?:why (?:is|so|that|can'?t|not)|how did you (?:get|arrive|come)|justify|explain (?:the|that|this|your))\b", re.I)
BULK = re.compile(r"\b(?:buy|take|order|get) more|\bbulk\b|quantity discount|more units|\bcombo\b|\bbundle\b|"
                  r"if i (?:buy|take|order|get) (?:more|another|one more|two|three|\d+)", re.I)
QUALITY = re.compile(r"\b(?:tell me (?:more )?about|details|features?|specs?|quality|material|durab\w*|genuine|original|worth it|any good|good (?:one|product)|review)\b", re.I)
THANKS = re.compile(r"^\s*(?:thanks|thank you|thx|ty)\b", re.I)
PERCENT_OFF = re.compile(r"(\d{1,2}(?:\.\d+)?)\s*(?:%|percent|per ?cent)\s*(?:off|discount|less|kam|cheaper|reduction)?", re.I)
ORDINALS = {"first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "fourth": 3, "4th": 3, "fifth": 4, "5th": 4,
            "sixth": 5, "6th": 5}
AGENT_CARD_Q = re.compile(
    r"\bwhat (?:can(?:'?t| ?not)?|won'?t|will(?: ?not|n'?t)?|are you (?:able|allowed|not allowed)(?: to)?) (?:you )?(?:negotiate|do|change|discuss)\b|"
    r"\bwhat can you not (?:do|negotiate|change)\b|"
    r"\bwhat(?:'s| is| are)? (?:negotiable|not negotiable|your (?:rules|limits|limitations|capabilities|terms|policy|policies))\b|"
    r"\bwhat do you negotiate\b|\bagent card\b|\bwhat are you (?:allowed|able) to\b|\bwhat can'?t you\b|\bis (?:the )?price negotiable\b|"
    r"\bhow do you work\b|\bwhat are your (?:limits|rules)\b", re.I)
LASTONE = re.compile(r"\b(?:cheapest|least expensive|most affordable)\b", re.I)


def stem(w):
    w = w.lower().strip("-")
    if w in SYNONYMS:
        w = SYNONYMS[w]
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and re.search(r"(?:ches|shes|sses|xes)$", w):
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def tokens(text):
    return [stem(t) for t in re.findall(r"[a-z0-9][a-z0-9\-]*", text.lower())]


class Catalogue:
    """Search index over the store: head noun, descriptive words, brand, colour, category."""

    def __init__(self, store):
        self.store = store
        self.idx = {}
        for sku, r in store.items():
            base, _, colour = r["name"].partition(",")
            words = tokens(base)
            self.idx[sku] = {"head": words[-1], "words": set(words), "brand": set(tokens(r["brand"])),
                             "colour": set(tokens(colour)), "cat": stem(r["category"]), "cat_raw": r["category"],
                             "full": set(words) | set(tokens(colour))}
        self.vocab = set().union(*[v["words"] | v["colour"] for v in self.idx.values()])
        self.heads = {v["head"] for v in self.idx.values()}

    def resolve(self, text):
        """-> dict(status, skus, candidates, note[, qty]). status: resolved | ambiguous | partial | category | unknown.

        One opening message may name several different products ("2 shirts and a watch"): each part between a
        connector is resolved on its own, and only if every part that actually names a product resolves to exactly
        one distinct product is the whole thing treated as one basket (with a 'qty' map, one leading number per
        part). A part with no product words at all ("my budget is 6000", "total") is a filler clause, not a failed
        product mention, so it is skipped rather than aborting the split - this is what lets a buyer open with
        several items and a total budget in the same message. Anything short of a clean split (a part that does
        name something, just not one single catalogue product) falls through unchanged to the single-product match
        below, so an ordinary message, or one that genuinely names only one product, behaves exactly as before.
        """
        sku_hits = []
        for m in SKU.finditer(text):
            s = m.group(0).upper()
            if s in self.store and s not in sku_hits:
                sku_hits.append(s)
        if sku_hits:
            return {"status": "resolved", "skus": sku_hits, "candidates": [], "note": None}
        parts = [p for p in CONNECTOR.split(text) if p.strip()]
        if len(parts) > 1:
            skus, qty = [], {}
            for p in parts:
                if self._is_filler(p):
                    continue
                r = self._resolve_one(p)
                sku = r["skus"][0] if r["status"] == "resolved" and len(r["skus"]) == 1 else None
                if sku is None or sku in qty:
                    skus = None
                    break
                skus.append(sku)
                lead = self._leading_qty(p)
                if lead:
                    qty[sku] = lead
            if skus:
                if len(skus) > 1:
                    qty = {k: qty.get(k, 1) for k in skus}   # several products: one each unless a number leads its part
                # one product: a number in another clause ("cap white, 2 pieces") is its overall quantity
                return {"status": "resolved", "skus": skus, "candidates": [], "note": None, "qty": qty}
        return self._resolve_one(text)

    def _is_filler(self, text):
        """True when a connector-split part names no product at all (budget/total talk, a leftover 'and'...),
        so it should be dropped from a multi-item split rather than treated as an unresolved product."""
        toks = tokens(text)
        if not toks:
            return True
        product_words = self.vocab | self.heads
        return not any(t in product_words for t in toks)

    @staticmethod
    def _leading_qty(phrase):
        m = LEADING_NUM.match(phrase.strip())
        if not m:
            return None
        g = m.group(1)
        return int(g) if g.isdigit() else NUMBER_WORDS.get(g.lower())

    def _resolve_one(self, text):
        """The original single-product match: everything resolve() did before multi-item splitting was added."""
        q = [t for t in tokens(text) if t not in STOP and not t.isdigit()]
        qs = set(q)
        if not qs:
            return {"status": "unknown", "skus": [], "candidates": [], "note": None}
        heads_hit = qs & self.heads
        scored = []
        for sku, v in self.idx.items():
            hit_extra = len(qs & (v["words"] - {v["head"]})) + len(qs & v["brand"]) + len(qs & v["colour"])
            if v["head"] in qs:
                scored.append((10 + hit_extra, sku))
        if scored:
            top = max(s for s, _ in scored)
            best = [sku for s, sku in scored if s == top]
            wanted_extra = qs - heads_hit
            exact = [sku for sku in best if self.idx[sku]["full"] >= qs - STOP and wanted_extra and len(qs) >= 3]
            if len(best) == 1:
                return {"status": "resolved", "skus": best, "candidates": [], "note": None}
            if exact and len(exact) == 1:
                return {"status": "resolved", "skus": exact, "candidates": [], "note": None}
            return {"status": "ambiguous", "skus": [], "candidates": self.rank(best), "note": None}
        # no head noun: words that only appear as modifiers (e.g. "laptop" in "Laptop Backpack") or a category word
        partial = [sku for sku, v in self.idx.items() if qs & (v["words"] | v["brand"] | v["colour"])]
        cats = {c for c, ws in CATEGORY_WORDS.items() if qs & ws}
        if cats and not (qs & self.vocab - {w for ws in CATEGORY_WORDS.values() for w in ws}):
            pool = [sku for sku, v in self.idx.items() if v["cat_raw"] in cats]
            kind = sorted(qs & set().union(*[CATEGORY_WORDS[c] for c in cats]))[0]
            return {"status": "category", "skus": [], "candidates": self.rank(pool), "note": kind, "categories": sorted(cats)}
        if partial:
            return {"status": "partial", "skus": [], "candidates": self.rank(partial), "note": ", ".join(sorted(qs))}
        if cats:
            pool = [sku for sku, v in self.idx.items() if v["cat_raw"] in cats]
            return {"status": "category", "skus": [], "candidates": self.rank(pool), "note": sorted(qs)[0], "categories": sorted(cats)}
        return {"status": "unknown", "skus": [], "candidates": [], "note": " ".join(sorted(qs))}

    def rank(self, skus):
        return sorted(skus, key=lambda s: (self.store[s]["stock"] == 0, self.store[s]["price"]))


BARE_NUMBER = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{2,3})+|\d{3,7})(?![\w%])")
QTY_WORDS = {"x", "unit", "pc", "pcs", "piece", "pair", "no", "nos", "item", "pack"}


def parse_money(text, vocab=frozenset()):
    """Every rupee amount mentioned. Returns [{value, per_unit, budget, span}] and the text with them masked."""
    found, taken = [], []

    def overlaps(a, b):
        return any(a < y and b > x for x, y in taken)

    def add(m, val, grp_end):
        s, e = m.start(), m.end()
        if overlaps(s, e):
            return
        taken.append((s, e))
        before = text[max(0, s - 22): s].lower()
        found.append({"value": int(round(val)), "span": (s, e), "per_unit": bool(PER_UNIT.match(text[e:e + 18])),
                      "budget": "budget" in before or "budget" in text[e:e + 12].lower()})

    for m in MONEY_WITH_CURRENCY.finditer(text):
        v = float(m.group(1).replace(",", "") or 0) * SCALE.get((m.group(2) or "").lower(), 1)
        add(m, v, m.end())
    for m in MONEY_WITH_SCALE.finditer(text):
        v = float(m.group(1).replace(",", "") or 0) * SCALE[m.group(2).lower()]
        add(m, v, m.end())
    for m in MONEY_AFTER_KEYWORD.finditer(text):
        add_span = re.search(r"[\d,]{3,}", m.group(0))
        s = m.start() + add_span.start()
        e = m.start() + add_span.end()
        fake = re.match(r".*", text)
        if not overlaps(s, e):
            taken.append((s, e))
            before = text[max(0, m.start() - 8): m.end()].lower()
            found.append({"value": int(m.group(1).replace(",", "")), "span": (s, e),
                          "per_unit": bool(PER_UNIT.match(text[e:e + 18])), "budget": "budget" in before})
    if not found:        # "I want it at 3500", "make it 4,200", "3500 only": a bare number that is not a quantity
        for m in BARE_NUMBER.finditer(text):
            s, e = m.start(), m.end()
            nxt = re.match(r"\s*([A-Za-z\-]+)", text[e:])
            word = stem(nxt.group(1)) if nxt else ""
            if word and (word in QTY_WORDS or word in vocab or word in {"unit", "piece", "pair", "item"}):
                continue
            found.append({"value": int(m.group(1).replace(",", "")), "span": (s, e), "per_unit": bool(PER_UNIT.match(text[e:e + 18])),
                          "budget": "budget" in text[max(0, s - 22):s].lower()})
            taken.append((s, e))
            break
    masked = list(text)
    for s, e in taken:
        for i in range(s, e):
            masked[i] = " "
    return found, "".join(masked)


def parse_quantities(masked, store):
    """Per-product quantity: the number just before a SKU/product mention; otherwise one overall quantity."""
    no_sku = SKU.sub(" ", masked)
    out = {}
    for m in re.finditer(r"(\d+|\b(?:%s)\b)\s*(?:x|\u00d7|units?|pcs|pieces?|pairs?|nos)?\s*(?:of\s+)?(?:the\s+)?(S\d{3})\b" % "|".join(NUMBER_WORDS), masked, re.I):
        n = int(m.group(1)) if m.group(1).isdigit() else NUMBER_WORDS[m.group(1).lower()]
        out[m.group(2).upper()] = n
    nums = []
    for m in re.finditer(r"(?<![\w.\-])(\d{1,3})(?![\w.%\-])|\b(" + "|".join(NUMBER_WORDS) + r")\b", no_sku, re.I):
        nums.append(int(m.group(1)) if m.group(1) else NUMBER_WORDS[m.group(2).lower()])
    for m in re.finditer(r"(?:^|\s)[x\u00d7]\s?(\d{1,3})\b", no_sku, re.I):
        nums.insert(0, int(m.group(1)))
    overall = nums[0] if nums else None
    return out, overall


def analyse(text, catalogue, has_basket):
    """Everything the desk needs to route one message."""
    text = (text or "").strip()
    money, masked = parse_money(text, catalogue.vocab | catalogue.heads)
    per_sku_qty, overall_qty = parse_quantities(masked, catalogue.store)
    res = catalogue.resolve(masked)
    if res.get("qty"):
        per_sku_qty = {**res["qty"], **per_sku_qty}       # an explicit SKU-coded quantity still wins if also present
    low = text.lower()
    a = {"text": text, "money": money, "resolve": res, "per_sku_qty": per_sku_qty, "overall_qty": overall_qty,
         "greeting": bool(GREETING.match(text)), "help": bool(HELP.search(text)),
         "accept": bool(ACCEPT.search(text)) and not money, "walk": bool(WALK.search(text)),
         "max_discount_q": bool(MAX_DISCOUNT_Q.search(text)), "extras": bool(EXTRAS.search(text)),
         "stock_q": bool(STOCK_Q.search(text)), "price_q": bool(PRICE_Q.search(text)),
         "bargain": bool(BARGAIN.search(text)),
         "objection": bool(OBJECTION.search(text)), "compare": bool(COMPARE.search(text)), "think": bool(THINK.search(text)),
         "why": bool(WHY.search(text)), "bulk": bool(BULK.search(text)), "quality": bool(QUALITY.search(text)),
         "thanks": bool(THANKS.match(text)), "agent_card": bool(AGENT_CARD_Q.search(text)), "cheapest": bool(LASTONE.search(text)),
         "wants_to_buy": bool(re.search(r"\b(?:want|need|buy|purchase|order|take|get|looking for|interested in|i'?d like|looking to)\b", low))}
    pm = PERCENT_OFF.search(text)
    a["percent_off"] = float(pm.group(1)) if pm and 0 < float(pm.group(1)) < 100 else None
    if a["percent_off"]:
        a["bargain"] = True
    # a bare "yes"/"ok" accepts only when there is an offer to accept (decided by the desk)
    a["affirm"] = bool(re.match(r"^\s*(?:yes|yep|yeah|ok(?:ay)?|sure|fine|alright)[\s!.]*$", low))
    return a


def pick_shown(text, shown, catalogue):
    """The buyer answers a list of products we just showed ("the white one", "the second", "the Pacevo"): the one shown
    product it points to, a shorter list when several still match equally, or None. Never guesses: a word that names a
    different kind of product gives None."""
    shown = [k for k in shown if k in catalogue.idx]
    if not shown:
        return None
    low = text.lower()
    m = re.search(r"\b(" + "|".join(ORDINALS) + r")\b|(?:option|number|no\.?|#)\s*(\d)\b", low)
    if m:
        i = ORDINALS[m.group(1)] if m.group(1) else int(m.group(2)) - 1
        return shown[i] if 0 <= i < len(shown) else None
    if re.search(r"\blast (?:one|option)\b", low):
        return shown[-1]
    q = {t for t in tokens(text) if t not in STOP and not t.isdigit()}
    if not q:
        return None
    heads = q & catalogue.heads
    if heads and not heads <= {catalogue.idx[k]["head"] for k in shown}:
        return None                                   # names another kind of product: a new search, not a pick
    score = {k: len(q & (catalogue.idx[k]["full"] | catalogue.idx[k]["brand"])) for k in shown}
    best = max(score.values())
    hits = [k for k, v in score.items() if v == best] if best > 0 else []
    if len(hits) > 1:
        hits = [k for k in hits if catalogue.store[k]["stock"] > 0] or hits   # a tie goes to what we can sell
    return hits[0] if len(hits) == 1 else (hits or None)


# words for things a shopper might ask for that this store does not sell at all
NOT_SOLD = {"laptop", "computer", "phone", "mobile", "smartphone", "tv", "television", "camera", "tablet", "speaker",
            "earbud", "charger", "console", "monitor", "printer", "gadget", "electronic"}
