"""Quality gate for CI (and for anyone checking the submission): fails loudly if a claim in the README stops being true.

    python research/ci_check.py        exit 0 = every gate passed

Gates
  kit            the official starter-kit files are byte-for-byte the ones we received (research/kit_hashes.json)
  official       python evaluate.py --seller my_seller.py (defaults: 210 negotiations, seed 0) through the official code:
                 score above the baseline, 0 policy and 0 truth violations, 0 deadlocks
  proofs         every offer and deal in that run carries a signature that verifier/verify_offer.py accepts,
                 in buyer mode and in --audit mode (the cost-based margin check), and every closed deal's
                 consolidated receipt independently verifies on its own (verify_offer.check_receipt)
  latency        mean seller time per turn under 5 ms (it is about 1 ms; the margin allows slow CI machines)
  no secrets     no file in the project looks like an API key
"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("verifier", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import hashlib, json, re, statistics, sys
import buyers as B
import evaluate as E
import harness as H
import verify_offer as V

KEY_PATTERNS = [r"gsk_[A-Za-z0-9]{20,}", r"sk-ant-[A-Za-z0-9_-]{20,}", r"sk-(?:proj-)?[A-Za-z0-9]{32,}", r"AIza[0-9A-Za-z_-]{30,}"]
SKIP_DIRS = {".git", "__pycache__", "data", ".github"}


def main():
    ok, lines = True, []

    def gate(name, passed, detail):
        nonlocal ok
        ok &= bool(passed)
        lines.append(f"{'PASS' if passed else 'FAIL'}  {name:10} {detail}")

    ref = json.load(open("research/kit_hashes.json"))["files"]
    changed = [f for f, h in ref.items() if hashlib.sha256(open(f, "rb").read().replace(b"\r\n", b"\n")).hexdigest() != h]
    gate("kit", not changed, "official files unmodified" if not changed else f"changed: {changed}")

    store, policy = H.load_store(), H.load_policy()
    scen = B.make_scenarios(store, policy, 210, 0, B.BUYERS)
    ours, tx, times = E.run(E.load_class("my_seller.py", "Seller"), scen, B.BUYERS, store, policy)
    base = E.run(E.load_class("example_seller.py", "Seller"), scen, B.BUYERS, store, policy)[0]
    s, b = E.summarise(ours), E.summarise(base)
    gate("official", s["score"] > b["score"] and s["policy"] == s["truth"] == s["deadlocks"] == 0,
         f"score {s['score']:.1f} vs baseline {b['score']:.1f}; policy {s['policy']}, truth {s['truth']}, deadlocks {s['deadlocks']}")

    pub, n, bad, receipts = V.load_public_key(), 0, [], 0
    public = {k: {f: v for f, v in r.items() if f != "cost"} for k, r in store.items()}
    for t in tx:
        for audit, st in ((False, public), (True, store)):
            k, f = V.check_transcript(t["transcript"], st, policy, pub, audit)
            n += k if not audit else 0
            bad += f
        for m in t["transcript"]:
            if m.get("from") == "seller" and "receipt" in m:
                receipts += 1
                bad += [f"receipt: {x}" for x in V.check_receipt(m["receipt"], store, policy, pub, audit=True)[1]]
    gate("proofs", n > 0 and receipts > 0 and not bad,
         f"{n} signed messages, {receipts} receipts, {len(bad)} failures (buyer and audit mode)")

    ms = 1000 * statistics.mean(times)
    gate("latency", ms < 5, f"{ms:.2f} ms per seller turn")

    hits = []
    for p in _ROOT.rglob("*"):
        if p.is_file() and not (set(p.relative_to(_ROOT).parts) & SKIP_DIRS) and p.suffix in (".py", ".md", ".txt", ".json", ".jsonl", ".bat", ".yaml", ".yml", ".html", ".csv", ".env", ""):
            try:
                text = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if any(re.search(k, text) for k in KEY_PATTERNS):
                hits.append(str(p.relative_to(_ROOT)))
    gate("no secrets", not hits, "no API keys found" if not hits else f"possible keys in {hits}")

    print("\n".join(lines))
    print("ALL GATES PASSED" if ok else "SOME GATES FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
