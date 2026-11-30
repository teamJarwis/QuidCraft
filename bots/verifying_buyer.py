"""Buyer agents that check the seller's signed offers before acting on them.

A buyer's AI agent should not take a seller's word for a price. These buyers are the official kit's three bots
(cooperative, hard_bargainer, manipulator) with one extra step: every offer is run through verifier/verify_offer.py
with only public data (the published catalogue without costs, policy.json and the store's public key). If an offer
fails, the buyer refuses it, says why, and leaves, before it could accept anything.

Bargaining is unchanged, so against an honest seller these buyers produce exactly the same deals as the originals.

    python evaluate.py --seller my_seller.py --buyers bots/verifying_buyer.py
"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("verifier", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
import json
import time

import buyers as B
import verify_offer as V

PUBLIC_KEY = V.load_public_key()
POLICY = json.load(open(_ROOT / "policy.json", encoding="utf-8"))


def published(store):
    """What a buyer can see: the catalogue without the cost column."""
    return {s: {k: v for k, v in r.items() if k != "cost"} for s, r in store.items()}


def verifying(cls):
    class Verifying(cls):
        def __init__(self, scenario, store, rng):
            super().__init__(scenario, store, rng)
            self.public_store = published(store)
            self.prev = None
            self.checked = 0
            self.rejected = None
            self.check_s = 0.0

        def respond(self, msg):
            if msg.get("type") == "offer":
                t0 = time.perf_counter()
                fails = V.check_proof(msg, self.public_store, POLICY, PUBLIC_KEY, self.prev)
                self.check_s += time.perf_counter() - t0
                self.checked += 1
                if fails:
                    self.rejected = fails
                    return {"type": "walk_away",
                            "text": "Your offer failed verification (" + fails[0] + "), so I can't rely on it. No deal."}
                self.prev = V.proof_hash(msg)
            return super().respond(msg)

    Verifying.__name__ = "Verifying" + cls.__name__
    return Verifying


BUYERS = {k: verifying(v) for k, v in B.BUYERS.items()}
