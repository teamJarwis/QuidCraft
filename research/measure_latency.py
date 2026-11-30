"""The one source for every latency and cost figure in the docs.   python research/measure_latency.py

Times my_seller.Seller.respond() on every turn of the official 210-negotiation run (seed 0), with everything a
submission turn does switched on (signed proof, combo side offer), and times verify_offer.check_proof on every signed
offer. Writes reports/latency.md and reports/latency.json. Figures depend on the machine; the report names it."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("verifier", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import json, platform, random, statistics, time
import buyers as B, harness as H, my_seller as M, verify_offer as V

store, policy = H.load_store(), H.load_policy()
pub = V.load_public_key()


class Timed:
    def __init__(self, inner):
        self.inner, self.ms = inner, []

    def start(self, nid):
        self.inner.start(nid)

    def respond(self, msg):
        t = time.perf_counter()
        out = self.inner.respond(msg)
        self.ms.append(1000 * (time.perf_counter() - t))
        return out


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def main(repeats=3):
    turn, check, signed = [], [], []
    for _ in range(repeats):
        seller = Timed(M.Seller(store, policy))
        for sc in B.make_scenarios(store, policy, 210, 0):
            res = H.run_negotiation(seller, B.BUYERS[sc["buyer"]](sc, store, random.Random(sc["seed"])), store, policy, sc["id"])
            signed += [m for m in res["transcript"] if m["from"] == "seller" and m.get("proof")]
        turn += seller.ms
    for m in signed[:2000]:
        t = time.perf_counter()
        V.check_proof(m, store, policy, pub)
        check.append(1000 * (time.perf_counter() - t))
    r = {"machine": f"{platform.processor() or platform.machine()}, Python {platform.python_version()}, {platform.system()}",
         "turns": len(turn), "turn_ms_median": round(statistics.median(turn), 2), "turn_ms_mean": round(statistics.mean(turn), 2),
         "turn_ms_p95": round(pct(turn, 0.95), 2), "check_ms_median": round(statistics.median(check), 2),
         "check_ms_p95": round(pct(check, 0.95), 2), "offers_checked": len(check),
         "signing": "pure Python (standard library only)" if getattr(M, "_VettedKey", None) is None else "cryptography package"}
    per_neg = len(turn) / (210 * repeats)
    r["seller_turns_per_negotiation"] = round(per_neg, 1)
    cpu_s = r["turn_ms_mean"] * per_neg
    r["cpu_seconds_per_1000_negotiations"] = round(cpu_s, 1)
    r["rupees_per_1000_negotiations_at_4_per_vcpu_hour"] = round(cpu_s / 3600 * 4, 3)
    json.dump(r, open("reports/latency.json", "w"), indent=1)
    md = ["# Latency and compute cost", "", f"`python research/measure_latency.py` on {r['machine']}; signing: "
          f"**{r['signing']}**.", "",
          "| Measure | Median | Mean | 95th percentile |", "|---|---|---|---|",
          f"| Seller turn, `Seller.respond()` with signed proof and combo side offer ({r['turns']} turns) | "
          f"{r['turn_ms_median']} ms | {r['turn_ms_mean']} ms | {r['turn_ms_p95']} ms |",
          f"| Checking one signed offer, `verify_offer.check_proof` ({r['offers_checked']} offers) | {r['check_ms_median']} ms | | "
          f"{r['check_ms_p95']} ms |", "",
          f"Compute per 1,000 negotiations ({r['seller_turns_per_negotiation']} seller turns each on average): {r['cpu_seconds_per_1000_negotiations']} CPU-seconds, "
          f"about ₹{r['rupees_per_1000_negotiations_at_4_per_vcpu_hour']} at ₹4 per vCPU-hour. No API, GPU or network "
          "is used by the scored seller.", "",
          "These are timings on one machine: a slower laptop can be 2x slower, which does not change the conclusion "
          "(well under 1 rupee per 1,000 negotiations). The docs quote the median from this file."]
    open("reports/latency.md", "w", encoding="utf-8").write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
