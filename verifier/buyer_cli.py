"""A buyer's verifier as its own process. It reads only public files and imports nothing from the seller.

    python verifier/buyer_cli.py offer   OFFER.json   --registry key_registry.json --catalogue catalogue.json --policy policy.json
                                         [--negotiation ID] [--sequence N] [--catalogue-version V] [--seen seen.json]
    python verifier/buyer_cli.py receipt RECEIPT.json --registry key_registry.json --catalogue catalogue.json --policy policy.json
                                         [--accepted accepted_lines.json]

catalogue.json is the published catalogue (a cost column, if present, is ignored). Prints one JSON object
{"valid": ..., "reasons": [...]} and exits 0 when valid, 1 when not, 2 on bad input."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import trust


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("offer", "receipt"))
    ap.add_argument("file")
    ap.add_argument("--registry", required=True)
    ap.add_argument("--catalogue", required=True)
    ap.add_argument("--policy", required=True)
    ap.add_argument("--negotiation")
    ap.add_argument("--sequence", type=int)
    ap.add_argument("--catalogue-version")
    ap.add_argument("--seen", help="file remembering accepted offers between runs (replay protection)")
    ap.add_argument("--accepted", help="JSON list of the lines the buyer believes it bought (receipt mode)")
    a = ap.parse_args(argv)
    try:
        registry = trust.KeyRegistry.load(a.registry)
        catalogue = load(a.catalogue)
        catalogue = {r["sku"]: r for r in catalogue} if isinstance(catalogue, list) else catalogue
        policy, doc = load(a.policy), load(a.file)
        if a.mode == "offer":
            guard = trust.ReplayGuard.load(a.seen) if a.seen else None
            res = trust.verify_offer(doc, registry, catalogue, policy, expected_negotiation=a.negotiation,
                                     expected_sequence=a.sequence, expected_catalogue_version=a.catalogue_version,
                                     replay_guard=guard)
            if guard is not None and res["valid"]:
                guard.save(a.seen)
        else:
            res = trust.verify_after_sale(doc, registry, catalogue, policy, load(a.accepted) if a.accepted else None)
    except (OSError, ValueError, KeyError) as e:
        print(json.dumps({"valid": False, "reasons": [{"check": "input", "reason": f"{type(e).__name__}: {e}"}]}))
        return 2
    print(json.dumps(res))
    return 0 if res["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
