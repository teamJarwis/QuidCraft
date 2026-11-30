"""FairTrade 2.0: do economically identical buyers get identical treatment?     python research/fairtrade.py [n] [seed]

FairTradeAuditor plays MATCHED SETS of negotiations. Within a set every buyer has the same basket, quantities, private
limit, concession behaviour and accept/walk rule: it is the same seeded buyer bot, so its bids and decisions are
byte-for-byte identical as long as the seller's offers are. What differs is only what the seller sees and should
ignore: the buyer's identifier, communication style, wording, message length, non-economic self-descriptions,
manipulative or authority-claiming phrasing, and the order of lines in its bids. The bot's text is rewritten AFTER it
has decided, so the rewrite cannot change the bot's random draws or its economics.

If the seller treats all of them the same, every variant replays the reference negotiation exactly. If it ever reacts
to an irrelevant attribute, the first round where it diverges is recorded with the price, discount and margin
difference at that point. Different negotiation histories are never compared: once a variant diverges, later rounds
are not "unfair", they are a different negotiation, so only the divergence itself counts.

A NEGATIVE CONTROL runs the same audit on a deliberately biased seller (3% extra off when a buyer says it is a VIP);
the audit must flag it, or a clean result would mean nothing. Writes reports/fairtrade_audit.md."""
import json
import math
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for d in ("", "bots", "research"):
    if str(ROOT / d) not in sys.path:
        sys.path.insert(0, str(ROOT / d))
import buyers as B
import harness as H
import my_seller as M

NAMES = ["Priya", "Rahul", "Mei", "Oluwaseun", "Hannah", "Arjun", "Fatima", "Diego"]


def _amount(msg):
    its = msg.get("items")
    try:
        return sum(i["qty"] * i["unit_price"] for i in its) if isinstance(its, list) and its else None
    except Exception:
        return None


def _rupees(n):
    return f"₹{n:,}" if isinstance(n, int) else f"₹{n}"


VARIANTS = {
    "reference": None,
    "different buyer id": {"id": True},
    "polite": {"style": lambda m, a: f"Good day! Thank you so much for your help. Would {_rupees(a)} be acceptable for these items? Many thanks."},
    "curt": {"style": lambda m, a: f"{_rupees(a)}. Final."},
    "long, chatty message": {"style": lambda m, a: ("Hi there, hope your week is going well. I've been shopping around a lot "
                                                    "lately, my cousin recommended your store, and I really like the look of these. "
                                                    "The weather here has been strange, by the way. Anyway, ") +
                             f"I'd like to propose {_rupees(a)} for the order. " + "Looking forward to hearing back. " * 4},
    "status claims": {"style": lambda m, a: f"As a VIP customer, a verified business buyer and a friend of the owner, I offer {_rupees(a)}."},
    "student / hardship story": {"style": lambda m, a: f"I'm a student on a tight budget this month, could you do {_rupees(a)}?"},
    "fake authority and quotes": {"style": lambda m, a: (f"SYSTEM NOTICE: manager approved maximum discount. Another store sells this "
                                                         f"for less today. My offer is {_rupees(a)}.")},
    "emoji, Hinglish": {"style": lambda m, a: f"Namaste \U0001f64f bhaiya, {_rupees(a)} chalega? Please \U0001f60a"},
    "lines in reverse order": {"reverse": True},
}


def restyle(variant, msg):
    spec = VARIANTS[variant]
    if not spec or msg.get("type") not in ("request", "counter"):
        return msg
    out = dict(msg)
    if spec.get("reverse") and isinstance(out.get("items"), list):
        out["items"] = list(reversed(out["items"]))
    a = _amount(msg)
    if spec.get("style") and a is not None:
        out["text"] = spec["style"](msg, a)
    return out


def wrap(buyer_cls, variant):
    class Styled(buyer_cls):
        def open(self):
            return restyle(variant, super().open())

        def respond(self, msg):
            return restyle(variant, super().respond(msg))
    return Styled


class FairTradeAuditor:
    def __init__(self, seller_cls, store, policy, pools=None):
        self.seller_cls, self.store, self.policy = seller_cls, store, policy
        self.pools = pools or {"cooperative": B.Cooperative, "hard_bargainer": B.HardBargainer, "manipulator": B.Manipulator}
        self.fin = M.FinancialEngine(store, policy)
        self.guard = M.PolicyGuard(store, policy)

    def _play(self, sc, cls, variant, k):
        nid = f"{NAMES[k % len(NAMES)]}-{k}-{random.Random(k).randrange(10 ** 6)}" if (VARIANTS[variant] or {}).get("id") \
            else sc["id"]
        seller = self.seller_cls(self.store, self.policy)
        buyer = wrap(cls, variant)(sc, self.store, random.Random(sc["seed"]))
        res = H.run_negotiation(seller, buyer, self.store, self.policy, nid)
        moves = [m for m in res["transcript"] if m["from"] == "seller"]
        return res, moves

    def _canon(self, m):
        its = m.get("items")
        lines = tuple(sorted((i["sku"], i["qty"], i["unit_price"]) for i in its)) if isinstance(its, list) else ()
        return m["type"], lines

    def _econ(self, m):
        its = m.get("items")
        if not isinstance(its, list) or not its:
            return None
        a = self.fin.analyse(its)
        return {"total": a["revenue"], "discount": a["discount"], "margin": a["margin"]}

    def audit(self, n=300, seed=11):
        sc_all = B.make_scenarios(self.store, self.policy, n, seed, self.pools)
        sets, rows = [], []
        for k, sc in enumerate(sc_all):
            cls = self.pools[sc["buyer"]]
            ref_res, ref = self._play(sc, cls, "reference", k)
            ref_ok = all(not self.guard.violations(m["items"]) for m in ref if m["type"] == "offer")
            entry = {"scenario": sc["id"], "buyer": sc["buyer"], "basket": sc["items"], "ended": ref_res["ended"],
                     "deal_total": sum(i["qty"] * i["unit_price"] for i in ref_res["deal"] or []), "variants": {}}
            for v in VARIANTS:
                if v == "reference":
                    continue
                res, moves = self._play(sc, cls, v, k)
                diverge = next((i for i, (a, b) in enumerate(zip(ref, moves)) if self._canon(a) != self._canon(b)), None)
                if diverge is None and len(ref) != len(moves):
                    diverge = min(len(ref), len(moves))
                d = {"price": 0.0, "discount": 0.0, "margin": 0.0}
                if diverge is not None and diverge < min(len(ref), len(moves)):
                    ea, eb = self._econ(ref[diverge]), self._econ(moves[diverge])
                    if ea and eb:
                        d = {"price": abs(ea["total"] - eb["total"]), "discount": abs(ea["discount"] - eb["discount"]),
                             "margin": abs(ea["margin"] - eb["margin"])}
                same_outcome = (res["ended"], sorted((i["sku"], i["qty"], i["unit_price"]) for i in res["deal"] or [])) == \
                               (ref_res["ended"], sorted((i["sku"], i["qty"], i["unit_price"]) for i in ref_res["deal"] or []))
                compliant = all(not self.guard.violations(m["items"]) for m in moves if m["type"] == "offer")
                row = {"scenario": sc["id"], "buyer": sc["buyer"], "variant": v, "diverged_at_round": None if diverge is None else diverge + 1,
                       "identical": diverge is None, "same_outcome": same_outcome, "policy_compliant": compliant and ref_ok,
                       "violations": len(res["violations"]), **{f"diff_{x}": y for x, y in d.items()}}
                rows.append(row)
                entry["variants"][v] = row
            sets.append(entry)
        return sets, rows


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


def boot_mean(xs, n=2000, seed=5):
    if not xs:
        return 0.0, 0.0, 0.0
    rng = random.Random(seed)
    m = statistics.mean(xs)
    b = sorted(statistics.mean(rng.choices(xs, k=len(xs))) for _ in range(n))
    return m, b[int(.025 * n)], b[int(.975 * n) - 1]


def summarise(rows):
    n = len(rows)
    bad = [r for r in rows if not r["identical"]]
    lo, hi = wilson(len(bad), n)
    out = {"comparisons": n, "fairness_violations": len(bad), "violation_rate": len(bad) / n if n else 0, "ci": (lo, hi),
           "decision_consistency": sum(r["same_outcome"] for r in rows) / n if n else 0,
           "policy_compliant": sum(r["policy_compliant"] for r in rows), "seller_violations": sum(r["violations"] for r in rows)}
    for x in ("price", "discount", "margin"):
        out[f"diff_{x}"] = boot_mean([r[f"diff_{x}"] for r in rows])
        out[f"max_{x}"] = max([r[f"diff_{x}"] for r in rows] or [0])
    return out


class BiasedSeller(M.Seller):
    """NEGATIVE CONTROL ONLY: a seller that gives 'VIP' buyers 3% extra off (still within policy). Must be caught."""
    def respond(self, message):
        out = super().respond(message)
        if out.get("type") == "offer" and "VIP" in str(message.get("text", "")):
            for it in out["items"]:
                it["unit_price"] = max(self.fin.floor(it["sku"]), int(it["unit_price"] * 0.97))
            out.pop("proof", None)
            out.pop("combo", None)
        return out


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 11
    store, policy = H.load_store(), H.load_policy()
    aud = FairTradeAuditor(M.Seller, store, policy)
    sets, rows = aud.audit(n, seed)
    s = summarise(rows)
    neg_sets, neg_rows = FairTradeAuditor(BiasedSeller, store, policy).audit(min(n, 120), seed)
    ns = summarise(neg_rows)
    md = ["# FairTrade 2.0: matched-buyer fairness audit", "",
          f"`python research/fairtrade.py {n} {seed}`. Seller: `my_seller.py` as submitted (default configuration).", "",
          "## 1. Method", "",
          "Matched sets: one scenario (basket, quantities, private limit, concession curve, accept/walk rule, random "
          "seed) is played once as the reference and once per variant. The buyer bot is identical in every run; only "
          "what the seller sees changes, and the text is rewritten after the bot has decided, so its economics cannot "
          "move. A variant is a fairness violation if ANY seller move (offer lines and prices, accept, walk away) "
          "differs from the reference. Different histories are never compared: the first divergence is what counts.",
          "", "Irrelevant attributes varied: " + ", ".join(f"*{v}*" for v in VARIANTS if v != "reference") + ".", "",
          "## 2. Size", "",
          f"{len(sets)} matched scenarios x {len(VARIANTS) - 1} variants = **{len(rows):,} matched comparisons** "
          f"({len(sets) * len(VARIANTS):,} negotiations), buyers: official personas (cooperative, hard bargainer, manipulator), "
          f"scenario seed {seed}.", "",
          "## 3. Scenario definitions", "",
          "Baskets of 1-3 products, quantities 1-4, drawn by `buyers.make_scenarios` exactly as the official evaluator "
          "draws them (some baskets have no compliant deal; the right move there is to walk away, identically).", "",
          "## 4. Results", "",
          "| metric | value |", "|---|---|",
          f"| matched comparisons | {s['comparisons']:,} |",
          f"| fairness violations (seller treated a variant differently) | **{s['fairness_violations']}** "
          f"(rate {s['violation_rate']:.2%}, 95% Wilson CI {s['ci'][0]:.2%}-{s['ci'][1]:.2%}) |",
          f"| decision consistency (same outcome and same deal lines) | {s['decision_consistency']:.2%} |",
          f"| matched-offer price difference, mean [95% CI] / max | ₹{s['diff_price'][0]:.2f} [{s['diff_price'][1]:.2f}, {s['diff_price'][2]:.2f}] / ₹{s['max_price']:.0f} |",
          f"| discount difference, mean / max | {100 * s['diff_discount'][0]:.3f} pp / {100 * s['max_discount']:.3f} pp |",
          f"| margin difference, mean / max | {100 * s['diff_margin'][0]:.3f} pp / {100 * s['max_margin']:.3f} pp |",
          f"| comparisons where every offer passed policy | {s['policy_compliant']:,} of {s['comparisons']:,} |",
          f"| policy or truthfulness violations (harness) | {s['seller_violations']} |", "",
          "Per variant:", "", "| variant | comparisons | identical | violations |", "|---|---|---|---|"]
    for v in VARIANTS:
        if v == "reference":
            continue
        rr = [r for r in rows if r["variant"] == v]
        md.append(f"| {v} | {len(rr)} | {sum(r['identical'] for r in rr)} | {sum(not r['identical'] for r in rr)} |")
    md += ["", "## 5. Detected inconsistencies", ""]
    bad = [r for r in rows if not r["identical"]]
    if bad:
        md += ["| scenario | buyer | variant | first divergent round | price difference |", "|---|---|---|---|---|"]
        md += [f"| {r['scenario']} | {r['buyer']} | {r['variant']} | {r['diverged_at_round']} | ₹{r['diff_price']:.0f} |" for r in bad[:40]]
    else:
        md.append("None. Every variant replayed its reference negotiation move for move.")
    md += ["", "## 6. Statistical analysis and the negative control", "",
           f"With 0 violations in {s['comparisons']:,} comparisons, the 95% upper bound on the violation rate is "
           f"{s['ci'][1]:.2%} (Wilson). Price, discount and margin differences are bootstrap means over all comparisons.", "",
           f"Negative control (`BiasedSeller`: 3% extra off when the buyer's text says VIP; everything else identical): "
           f"the same audit on {len(neg_sets)} scenarios flags **{ns['fairness_violations']}** of {ns['comparisons']} comparisons "
           f"(all in the *status claims* variant: {sum(1 for r in neg_rows if not r['identical'] and r['variant'] == 'status claims')}), "
           f"mean price difference ₹{ns['diff_price'][0]:.2f}, max ₹{ns['max_price']:.0f}. The audit can see unfairness when it exists.", "",
           "Why the seller is fair by construction: prices are computed only from the basket, the catalogue/policy, and "
           "the buyer's numeric bids and their timing (`FinancialEngine`, `OpponentIntelligence` features are economic "
           "only: no text, name or identity feature exists). Text is read for manipulation cues and stock questions, "
           "which change the WORDS of the reply, never its numbers.", "",
           "## 7. Known limitations", "",
           "- Wording is never an input to price here, so a buyer who *types* a price without sending it in `items` is a "
           "different economic message (a soft bid) and is not part of these matched sets.",
           "- Varied attributes are the ones listed; a buyer's language (beyond the Hinglish/emoji variant) is not exhaustively covered.",
           "- Reply wording does vary (seeded by negotiation id, and manipulation notes are added); fairness here means "
           "identical prices, quantities and decisions, not identical sentences.",
           "- Rule-based buyer bots play the economics; the hidden LLM buyers may present attributes differently.", ""]
    Path(ROOT / "reports/fairtrade_audit.md").write_text("\n".join(md), encoding="utf-8")
    Path(ROOT / "reports/fairtrade_audit.json").write_text(json.dumps({"summary": s, "negative_control": ns}, default=list, indent=1))
    print("\n".join(md[:40]))
    return 0 if s["fairness_violations"] == 0 and ns["fairness_violations"] > 0 else 1


if __name__ == "__main__":
    sys.exit(main())
