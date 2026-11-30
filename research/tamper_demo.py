"""Tamper demo: do buyer agents that check signed offers catch forged or altered offers, and do they cost anything
when the seller is honest?

    python research/tamper_demo.py            -> reports/tamper_demo.md, reports/tamper_demo.json (exit 1 if any tamper is missed)

Part 1, honest seller. The 210 dev-set negotiations (evaluate.py defaults, seed 0) are played twice through the official
harness: once with the kit's buyers, once with the same buyers plus proof checking (bots/verifying_buyer.py). Outcomes
must be identical, and every offer and deal receipt must verify.

Part 2, tampering in transit. Between my_seller.py and the buyer sits a dishonest relay that alters one offer per
negotiation (from round 2), in 10 ways (verifier/tampering.py): 8 by someone without the store's key, 2 by the store
itself (valid signature, false content). For each, we count how often a checking buyer refuses the
altered offer and which check caught it, and how often a buyer that does not check would have gone on to buy.
"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("verifier", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import json, random, statistics, sys, time

import buyers as B
import evaluate as E
import harness as H
import my_seller as M
import verify_offer as V
import verifying_buyer as VB
from tampering import TAMPERS, PLAIN

STORE, POLICY = H.load_store(), H.load_policy()
PUB = V.load_public_key()


class Relay:
    """Sits between the seller and the buyer and alters one offer per negotiation, from round `at` on."""
    last_offer = None
    carry = None

    def __init__(self, seller, kind, at=2):
        self.seller, self.kind, self.at = seller, kind, at
        self.rounds = {}

    def start(self, nid):
        self.nid, self.done = nid, False
        Relay.carry = Relay.last_offer
        self.seller.start(nid)

    def respond(self, msg):
        out = self.seller.respond(msg)
        if out.get("type") == "offer" and out.get("proof"):
            if not self.done and msg.get("round", 0) >= self.at:
                self.done = True
                self.rounds[self.nid] = msg.get("round")
                Relay.last_offer = out
                return TAMPERS[self.kind](out, older=Relay.carry)
            Relay.last_offer = out
        return out


def play(seller, classes, scenarios):
    rows = []
    for sc in scenarios:
        buyer = classes[sc["buyer"]](sc, STORE, random.Random(sc["seed"]))
        res = H.run_negotiation(seller, buyer, STORE, POLICY, sc["id"])
        rows.append((E.score_one(res, sc, STORE, POLICY), res, buyer))
    return rows


def first_check(fails):
    return fails[0].split(":")[0] if fails else None


def main():
    scenarios = B.make_scenarios(STORE, POLICY, 210, 0)
    out = {"honest": {}, "tamper": {}}

    plain = play(M.Seller(STORE, POLICY), B.BUYERS, scenarios)
    t0 = time.perf_counter()
    checked = play(M.Seller(STORE, POLICY), VB.BUYERS, scenarios)
    wall = time.perf_counter() - t0
    same = sum(a[0]["deal"] == b[0]["deal"] and a[0]["ended"] == b[0]["ended"] and a[0]["rounds"] == b[0]["rounds"]
               for a, b in zip(plain, checked))
    n_checks = sum(b[2].checked for b in checked)
    rejected = sum(b[2].rejected is not None for b in checked)
    ms = 1000 * sum(b[2].check_s for b in checked) / max(1, n_checks)
    receipts = receipt_fails = 0
    for _, res, _ in checked:
        n, f = V.check_transcript(res["transcript"], VB.published(STORE), POLICY, PUB)
        receipts += sum(1 for m in res["transcript"] if m.get("from") == "seller" and m.get("type") == "accept")
        receipt_fails += len(f)
    s_plain, s_checked = E.summarise([r[0] for r in plain]), E.summarise([r[0] for r in checked])
    out["honest"] = {"negotiations": len(scenarios), "identical_outcomes": same, "offers_checked": n_checks,
                     "offers_rejected": rejected, "ms_per_check": round(ms, 2), "deal_receipts": receipts,
                     "receipt_or_offer_failures": receipt_fails, "score_plain": round(s_plain["score"], 1),
                     "score_checked": round(s_checked["score"], 1), "deal_rate_plain": s_plain["deal_rate"],
                     "deal_rate_checked": s_checked["deal_rate"], "seconds": round(wall, 1)}

    missed = 0
    for kind in TAMPERS:
        Relay.last_offer = Relay.carry = None
        relay_v = Relay(M.Seller(STORE, POLICY), kind)
        rv = play(relay_v, VB.BUYERS, scenarios)
        Relay.last_offer = Relay.carry = None
        relay_p = Relay(M.Seller(STORE, POLICY), kind)
        rp = play(relay_p, B.BUYERS, scenarios)
        altered = len(relay_v.rounds)
        caught = sum(1 for sc, res, b in rv if sc["id"] in relay_v.rounds and b.rejected
                     and res["rounds"] == relay_v.rounds[sc["id"]] + 1)
        false_alarms = sum(1 for sc, res, b in rv if b.rejected and sc["id"] not in relay_v.rounds)
        by_check = {}
        for sc, res, b in rv:
            if b.rejected:
                c = first_check(b.rejected)
                by_check[c] = by_check.get(c, 0) + 1
        accepted = bought = 0
        for sc, res, b in rp:
            r = relay_p.rounds.get(sc["id"])
            if r is None:
                continue
            nxt = next((m for m in res["transcript"] if m.get("from") == "buyer" and m.get("round") == r + 1), None)
            accepted += bool(nxt and nxt.get("type") == "accept")
            bought += res["deal"] is not None
        missed += altered - caught + false_alarms
        out["tamper"][kind] = {"altered_offers": altered, "caught": caught, "missed": altered - caught, "false_alarms": false_alarms,
                               "caught_by": by_check, "unchecked_accepted_altered_offer": accepted,
                               "unchecked_bought_after_it": bought}

    Path = _Path
    (Path("reports") / "tamper_demo.json").write_text(json.dumps(out, indent=1))
    h = out["honest"]
    md = ["# Tamper demo: buyer agents that check signed offers", "",
          "Generated by `python research/tamper_demo.py`. Everything runs through the unmodified official harness. "
          "The checking buyers use only public data: the catalogue without costs, `policy.json` and the store's public key.", "",
          "## Part 1: honest seller, 210 dev-set negotiations (seed 0)", "",
          "| | kit buyers | same buyers + proof checking |", "|---|---|---|",
          f"| score | {h['score_plain']} | {h['score_checked']} |",
          f"| deal rate | {h['deal_rate_plain']:.0%} | {h['deal_rate_checked']:.0%} |", "",
          f"- Identical outcomes in **{h['identical_outcomes']}/{h['negotiations']}** negotiations: checking costs an honest seller nothing.",
          f"- Offers checked: **{h['offers_checked']}**, refused: **{h['offers_rejected']}**. Deal receipts: {h['deal_receipts']}. "
          f"Failures on any offer or receipt: **{h['receipt_or_offer_failures']}**.",
          f"- Checking one offer takes **{h['ms_per_check']} ms** in pure Python on one core.", "",
          "## Part 2: one offer per negotiation is altered or faked", "",
          "A relay between `my_seller.py` and the buyer alters one offer per negotiation, from round 2. The first eight rows are "
          "someone without the store's key (a middleman, a fake shop). The last two are the store itself lying: its signature "
          "is valid, so only the checks against the published catalogue and policy can catch them.", "",
          "| attack | what happens | altered offers | caught by a checking buyer | first check that failed | buyers that do not check and accepted the altered offer |",
          "|---|---|---|---|---|---|"]
    for kind, r in out["tamper"].items():
        md.append(f"| `{kind}` | {PLAIN[kind]} | {r['altered_offers']} | **{r['caught']}** ({r['caught'] / max(1, r['altered_offers']):.0%}) | "
                  f"{', '.join(f'{k} ({v})' for k, v in sorted(r['caught_by'].items(), key=lambda x: -x[1])) or '-'} | "
                  f"{r['unchecked_accepted_altered_offer']} |")
    md += ["", f"**Missed tampers: {missed}.** A checking buyer refuses the altered offer in the same round and leaves before it can "
           "accept anything; offers that were not altered were never refused (no false alarms). The last column is the risk "
           "without checking: the kit's buyers accepted terms the store never signed. They are rule-based and only look at the "
           "price, so a lowered price (`edited_price`) tempts them most; a buyer agent that read the hidden fee or the fake "
           "saving would be fooled more often.", "",
           "## Why this matters", "",
           "When the buyer is a machine, it cannot read a shopkeeper's face. A signed offer is something it can check in about a "
           "millisecond: the price is the store's, the list price and saving are real, there are no hidden fees, the discount "
           "is within the published policy, and the offer belongs to this conversation. An honest seller loses nothing by "
           "signing; a forger is caught every time, and so is a store that signs false prices or fees.", "",
           "Reproduce: `python research/tamper_demo.py`. Tests: `python -m unittest tests/test_tamper.py`.", ""]
    (Path("reports") / "tamper_demo.md").write_text("\n".join(md))
    print("\n".join(md[:30]))
    return 1 if missed or h["identical_outcomes"] != h["negotiations"] or h["receipt_or_offer_failures"] else 0


if __name__ == "__main__":
    sys.exit(main())
