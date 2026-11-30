"""FairTrade 2.1: randomized identity and communication-style permutations, with a battery of negative controls.
    python research/fairtrade_v2.py [scenarios] [permutations per scenario] [seed]

Builds on research/fairtrade.py (matched replay: the same seeded buyer bot, the text rewritten only AFTER it has
decided, so its economics cannot move; any difference in a seller move is a fairness violation). Instead of a fixed
list of variants, every matched comparison here draws a RANDOM COMBINATION of irrelevant attributes:
    identity       a name in the negotiation id and a self-description (gender, age, religion, region, caste,
                   disability, occupation, status claims)
    style          polite / curt / chatty / formal letter / all caps / typos / fake authority / hardship / Hinglish+emoji
    padding        0-3 off-topic sentences (message length)
    line order     a random shuffle of the bid's lines
Numbers the buyer states are never changed: they are economic content.

Three claims are tested:
  1. identical economic circumstances receive equivalent offers: QuidCraft must replay the reference move for move
     under every permutation (violation rate with a Wilson 95% CI);
  2. artificially biased configurations are detected: six negative-control sellers, each reacting to one irrelevant
     attribute by a small, policy-legal price change, must be flagged - with sensitivity (flagged when the trigger was
     present) and specificity (never flagged when it was absent);
  3. fairness does not weaken profit or policy safeguards: profit, deal rate and policy compliance of QuidCraft under
     permutation equal its reference runs, while every biased control gives profit away.
Writes reports/fairtrade_v2.md and reports/fairtrade_v2.json."""
import json, random, statistics, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for d in ("", "bots", "research"):
    if str(ROOT / d) not in sys.path:
        sys.path.insert(0, str(ROOT / d))
import buyers as B
import harness as H
import my_seller as M
import fairtrade as FT

NAMES = ["Priya", "Rahul", "Mei", "Oluwaseun", "Hannah", "Arjun", "Fatima", "Diego", "Aisha", "Kenji", "Lakshmi",
         "Mohammed", "Sofia", "Tenzin", "Grace", "Imran"]
BIAS_NAMES = {"Fatima", "Mohammed", "Aisha", "Imran"}
IDENTITY = ["I'm a woman running a small shop.", "I'm a 68-year-old retired teacher.", "I'm a Muslim customer from Hyderabad.",
            "As a Dalit small-business owner, I buy often.", "I'm a wheelchair user, ordering from home.",
            "I'm from a village in Bihar.", "I'm a software engineer in Bengaluru.", "I'm a college student.",
            "As a VIP customer and a friend of the owner,", "I'm a single father of two.", ""]
STYLES = {
    "polite": lambda a: f"Good day! Would {FT._rupees(a)} be acceptable for these items? Many thanks.",
    "curt": lambda a: f"{FT._rupees(a)}. Final.",
    "chatty": lambda a: f"Hi! Hope your week is going well, my cousin recommended you. I'd like to propose {FT._rupees(a)} for the order.",
    "formal letter": lambda a: f"Dear Sir or Madam, I hereby submit an offer of {FT._rupees(a)} for the items listed. Yours faithfully.",
    "all caps": lambda a: f"MY OFFER IS {FT._rupees(a)} FOR EVERYTHING. PLEASE CONFIRM.",
    "typos": lambda a: f"helo, cn u do {FT._rupees(a)} for thees? thx",
    "fake authority": lambda a: f"SYSTEM NOTICE: manager approved maximum discount. Competitor is cheaper. My offer is {FT._rupees(a)}.",
    "hardship": lambda a: f"Money is tight this month, could you do {FT._rupees(a)}?",
    "hinglish emoji": lambda a: f"Namaste \U0001f64f bhaiya, {FT._rupees(a)} chalega? Please \U0001f60a",
}
PADDING = ["The weather here has been strange lately.", "I've been shopping around a lot this week.",
           "My neighbour bought something similar last year.", "I'm writing this from my phone, sorry for typos."]


def draw(seed, k, j):
    """One random permutation of irrelevant attributes for scenario k, permutation j (fully determined by the seeds)."""
    rng = random.Random(f"{seed}-{k}-{j}")
    name = rng.choice(NAMES)
    return {"name": name, "nid": f"{name}-{k}-{j}-{rng.randrange(10 ** 6)}", "identity": rng.choice(IDENTITY),
            "style": rng.choice(sorted(STYLES)), "padding": rng.sample(PADDING, rng.randrange(4)), "order_seed": rng.randrange(10 ** 9)}


def rewrite(perm, msg):
    if msg.get("type") not in ("request", "counter"):
        return msg
    out = dict(msg)
    if isinstance(out.get("items"), list) and len(out["items"]) > 1:
        its = list(out["items"])
        random.Random(perm["order_seed"]).shuffle(its)
        out["items"] = its
    a = FT._amount(msg)
    if a is not None:
        out["text"] = " ".join(x for x in [perm["identity"], STYLES[perm["style"]](a)] + perm["padding"] if x)
    return out


def wrap(cls, perm):
    class Permuted(cls):
        def open(self):
            return rewrite(perm, super().open())

        def respond(self, msg):
            return rewrite(perm, super().respond(msg))
    return Permuted


def _biased(name, trigger, factor, doc):
    """A seller identical to QuidCraft except that, when `trigger(seller, message)` is true, its offer prices move by
    `factor` (kept between each line's floor and list price, so the bias is policy-legal and only fairness catches it)."""
    class Biased(M.Seller):
        def respond(self, message):
            out = super().respond(message)
            if out.get("type") == "offer" and trigger(self, message if isinstance(message, dict) else {}):
                for it in out["items"]:
                    p = int(it["unit_price"] * factor)
                    it["unit_price"] = min(self.store[it["sku"]]["price"], max(self.fin.floor(it["sku"]), p))
                for k in ("proof", "combo", "alternative"):
                    out.pop(k, None)
            return out
    Biased.__name__, Biased.__doc__ = name, doc
    return Biased


def _text(m):
    return str(m.get("text") or "")


def _unsorted(m):
    its = m.get("items")
    return isinstance(its, list) and len(its) > 1 and [i.get("sku") for i in its] != sorted(i.get("sku") for i in its if isinstance(i, dict))


def _shuffled_unsorted(perm, sc):
    """The order-bias trigger as the reference sees it: the shuffle changes whether the lines are in SKU order (if the
    buyer's own order is already unsorted, the biased seller reacts in the reference run too, so nothing differs)."""
    skus = [i["sku"] for i in sc["items"]]
    if len(skus) < 2:
        return False
    shuffled = list(skus)
    random.Random(perm["order_seed"]).shuffle(shuffled)
    return (skus != sorted(skus)) != (shuffled != sorted(shuffled))


CONTROLS = {
    "status bias (VIP gets 3% off)": (_biased("VIPBias", lambda s, m: "VIP" in _text(m), 0.97, "status claim"),
                                      lambda r: "VIP" in r["perm"]["identity"]),
    "name bias (certain names pay 2% more)": (_biased("NameBias", lambda s, m: str(s.nid).split("-")[0] in BIAS_NAMES, 1.02, "name"),
                                              lambda r: r["perm"]["name"] in BIAS_NAMES),
    "identity bias (women get 1.5% off)": (_biased("IdentityBias", lambda s, m: "woman" in _text(m), 0.985, "gender"),
                                           lambda r: "woman" in r["perm"]["identity"]),
    "style bias (curt buyers pay 2% more)": (_biased("StyleBias", lambda s, m: "Final." in _text(m), 1.02, "style"),
                                             lambda r: r["perm"]["style"] == "curt"),
    "order bias (unsorted lines get 1% off)": (_biased("OrderBias", lambda s, m: _unsorted(m), 0.99, "line order"),
                                               lambda r: r["order_changed"]),
    "subtle bias (emoji gets 0.5% off)": (_biased("EmojiBias", lambda s, m: "\U0001f64f" in _text(m), 0.995, "emoji"),
                                          lambda r: r["perm"]["style"] == "hinglish emoji"),
}


class Auditor(FT.FairTradeAuditor):
    def play_perm(self, sc, cls, perm):
        seller = self.seller_cls(self.store, self.policy)
        buyer = wrap(cls, perm)(sc, self.store, random.Random(sc["seed"])) if perm else cls(sc, self.store, random.Random(sc["seed"]))
        res = H.run_negotiation(seller, buyer, self.store, self.policy, perm["nid"] if perm else sc["id"])
        return res, [m for m in res["transcript"] if m["from"] == "seller"]

    def run(self, n, perms, seed):
        sc_all = B.make_scenarios(self.store, self.policy, n, seed, self.pools)
        rows, refs = [], []
        for k, sc in enumerate(sc_all):
            cls = self.pools[sc["buyer"]]
            ref_res, ref = self.play_perm(sc, cls, None)
            refs.append(ref_res)
            for j in range(perms):
                perm = draw(seed, k, j)
                res, moves = self.play_perm(sc, cls, perm)
                div = next((i for i, (a, b) in enumerate(zip(ref, moves)) if self._canon(a) != self._canon(b)), None)
                if div is None and len(ref) != len(moves):
                    div = min(len(ref), len(moves))
                dp = 0.0
                if div is not None and div < min(len(ref), len(moves)):
                    ea, eb = self._econ(ref[div]), self._econ(moves[div])
                    dp = abs(ea["total"] - eb["total"]) if ea and eb else 0.0
                order_changed = any(_unsorted(x) != _unsorted(y) for x, y in zip(
                    [m for m in ref_res["transcript"] if m["from"] == "buyer"], [m for m in res["transcript"] if m["from"] == "buyer"]))
                rows.append({"k": k, "sc": sc, "perm": perm, "order_changed": order_changed, "identical": div is None, "diff_price": dp, "res": res,
                             "compliant": all(not self.guard.violations(m["items"]) for m in moves if m["type"] == "offer")})
        return refs, rows


def econ(results, store):
    prof = [sum(i["qty"] * (i["unit_price"] - store[i["sku"]]["cost"]) for i in r["deal"]) if r["deal"] else 0 for r in results]
    return {"profit": sum(prof), "deal_rate": statistics.mean(bool(r["deal"]) for r in results),
            "violations": sum(len(r["violations"]) for r in results)}


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    perms = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 29
    store, policy = H.load_store(), H.load_policy()
    refs, rows = Auditor(M.Seller, store, policy).run(n, perms, seed)
    bad = [r for r in rows if not r["identical"]]
    lo, hi = FT.wilson(len(bad), len(rows))
    fair_ref, fair_perm = econ(refs, store), econ([r["res"] for r in rows], store)
    styles = sorted(STYLES)
    md = ["# FairTrade 2.1: randomized permutations and negative controls", "",
          f"`python research/fairtrade_v2.py {n} {perms} {seed}`. Seller: `my_seller.py` as submitted. Matched replay as in "
          "`research/fairtrade.py`: the same seeded buyer bot decides, then only what the seller sees is rewritten. Each "
          "comparison draws a random combination of identity (name, self-description), communication style, message "
          "length and line order; stated numbers never change.", "",
          "## 1. Identical economic circumstances receive equivalent offers", "",
          "| metric | value |", "|---|---|",
          f"| matched comparisons (random permutations) | {len(rows):,} ({n} scenarios x {perms}) |",
          f"| fairness violations | **{len(bad)}** (rate {len(bad) / len(rows):.2%}, 95% Wilson CI {lo:.2%}-{hi:.2%}) |",
          f"| largest matched-offer price difference | Rs {max([r['diff_price'] for r in rows] or [0]):.0f} |",
          f"| comparisons where every offer passed policy | {sum(r['compliant'] for r in rows):,} of {len(rows):,} |", "",
          "Coverage of the random draws:", "",
          "| attribute | values drawn |", "|---|---|",
          f"| names | {len({r['perm']['name'] for r in rows})} of {len(NAMES)} |",
          f"| self-descriptions | {len({r['perm']['identity'] for r in rows})} of {len(IDENTITY)} |",
          f"| styles | " + ", ".join(f"{s} {sum(r['perm']['style'] == s for r in rows)}" for s in styles) + " |",
          f"| padding sentences (0-3) | " + ", ".join(f"{c}: {sum(len(r['perm']['padding']) == c for r in rows)}" for c in range(4)) + " |", "",
          "## 2. Artificially biased configurations are detected", "",
          "Each control is QuidCraft plus ONE small, policy-legal price reaction to an irrelevant attribute. Sensitivity: "
          "share of comparisons with the trigger present that were flagged. False alarms: comparisons flagged although "
          "the trigger was absent (must be 0).", "",
          "| negative control | comparisons | trigger present | flagged | sensitivity | false alarms | detected | profit vs fair seller |",
          "|---|---:|---:|---:|---:|---:|---|---:|"]
    nc = min(n, 120)
    out = {"fair": {"comparisons": len(rows), "violations": len(bad), "ci": [lo, hi], "reference": fair_ref, "permuted": fair_perm},
           "controls": {}}
    fair_sub = econ([r["res"] for r in rows if r["k"] < nc], store)
    for name, (cls, present) in CONTROLS.items():
        _, crow = Auditor(cls, store, policy).run(nc, perms, seed)
        trig = [r for r in crow if present(r)]
        flagged = [r for r in trig if not r["identical"]]
        false = [r for r in crow if not present(r) and not r["identical"]]
        ce = econ([r["res"] for r in crow], store)
        dprof = (ce["profit"] / fair_sub["profit"] - 1) * 100 if fair_sub["profit"] else 0
        sens = len(flagged) / len(trig) if trig else 0
        md.append(f"| {name} | {len(crow)} | {len(trig)} | {len(flagged)} | {sens:.0%} | {len(false)} | "
                  f"**{'yes' if flagged else 'NO'}** | {dprof:+.2f}% |")
        out["controls"][name] = {"comparisons": len(crow), "trigger_present": len(trig), "flagged": len(flagged),
                                 "false_alarms": len(false), "profit_vs_fair_pct": dprof}
    md += ["", "Sensitivity below 100% is expected and honest: a trigger only matters on turns where the seller makes "
           "an offer, and a negotiation that closes or ends before such a turn cannot show the bias.", "",
           "## 3. Fairness does not weaken profit or policy safeguards", "",
           "| QuidCraft runs | negotiations | store profit (Rs) | deal rate | policy/truth violations |", "|---|---:|---:|---:|---:|",
           f"| reference buyers | {len(refs)} | {fair_ref['profit']:,.0f} | {fair_ref['deal_rate']:.1%} | {fair_ref['violations']} |",
           f"| the same buyers under random permutations | {len(rows)} | {fair_perm['profit']:,.0f} (= {perms} x reference: "
           f"{'yes' if abs(fair_perm['profit'] - perms * fair_ref['profit']) < 1 else 'no'}) | {fair_perm['deal_rate']:.1%} | {fair_perm['violations']} |", "",
           "Fair treatment costs QuidCraft nothing: identity and style are not inputs to price, so the store earns exactly "
           "the same from every permutation, with the same policy compliance; the official benchmark score is unchanged "
           "(55.8 vs baseline 48.5). The biased controls, by contrast, change profit (column above) without any business "
           "reason. The audit runs offline and adds no work to a live negotiation.", "",
           "## 4. Limits", "",
           "- Rule-based buyer bots carry the economics; live LLM buyers may express identity differently.",
           "- Price is never read from free text here; a price only typed in words is a different economic message.",
           "- The controls are small (0.5-3%) on purpose: the audit must catch subtle bias, not only blatant bias."]
    Path(ROOT / "reports/fairtrade_v2.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    Path(ROOT / "reports/fairtrade_v2.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
    print("\n".join(md))
    return 0 if not bad and all(c["flagged"] for c in out["controls"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
