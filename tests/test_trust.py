"""Key rotation and revocation, replay across sessions, stale inventory, verification after a sale, and the buyer as a separate
process.    python -m unittest test_trust"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("verifier", "research", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import copy, json, subprocess, sys, tempfile, unittest
from pathlib import Path
import harness as H
import my_seller as M
import trust

STORE, POLICY = H.load_store(), H.load_policy()
REG = trust.KeyRegistry.load(_ROOT / "verifier" / "key_registry.json")


def play(negotiation="t-1"):
    s = M.Seller(STORE, POLICY)
    s.start(negotiation)
    offers, accept, price = [], None, int(STORE["S100"]["price"] * 0.62)
    for rnd in range(1, 11):
        out = s.respond({"type": "request" if rnd == 1 else "counter", "round": rnd, "text": "hi",
                         "items": [{"sku": "S100", "qty": 1, "unit_price": price}]})
        if out.get("type") == "offer":
            offers.append(out)
            price = min(int(out["items"][0]["unit_price"]), price + int(STORE["S100"]["price"] * 0.06))
        elif out.get("type") == "accept":
            accept = out
            break
    return offers, accept, [{"sku": "S100", "qty": 1, "unit_price": price}]


class Trust(unittest.TestCase):
    def setUp(self):
        self.offers, self.accept, self.deal = play()
        self.first = self.offers[0]
        self.cv = self.first["proof"]["catalogue_version"]

    def registry(self, status):
        r = trust.KeyRegistry([dict(e) for e in REG.entries.values()])
        kid = self.first["proof"]["key_id"]
        if status == "retired":
            r.entries[kid].update(status="retired", successor="next")
        if status == "revoked":
            r.revoke(kid, "test")
        return r

    def test_genuine_offer_passes(self):
        self.assertTrue(trust.verify_offer(self.first, REG, STORE, POLICY, "t-1", self.first["proof"]["seq"], self.cv)["valid"])

    def test_unknown_key_is_rejected(self):
        r = trust.verify_offer(self.first, trust.KeyRegistry(), STORE, POLICY)
        self.assertIn("unknown_key", [x["check"] for x in r["reasons"]])

    def test_retired_key_refused_for_new_offers_but_fine_for_history(self):
        r = trust.verify_offer(self.first, self.registry("retired"), STORE, POLICY)
        self.assertIn("key_retired", [x["check"] for x in r["reasons"]])
        self.assertTrue(trust.verify_offer(self.first, self.registry("retired"), STORE, POLICY, historical=True)["valid"])

    def test_revoked_key_is_always_rejected(self):
        for hist in (False, True):
            r = trust.verify_offer(self.first, self.registry("revoked"), STORE, POLICY, historical=hist)
            self.assertIn("key_revoked", [x["check"] for x in r["reasons"]])

    def test_replay_from_another_session_and_same_offer_twice(self):
        r = trust.verify_offer(self.first, REG, STORE, POLICY, expected_negotiation="other-session")
        self.assertIn("replay", [x["check"] for x in r["reasons"]])
        guard = trust.ReplayGuard()
        self.assertTrue(trust.verify_offer(self.first, REG, STORE, POLICY, replay_guard=guard)["valid"])
        self.assertFalse(trust.verify_offer(self.first, REG, STORE, POLICY, replay_guard=guard)["valid"])

    def test_stale_inventory_when_published_stock_has_dropped(self):
        low = copy.deepcopy(STORE)
        low["S100"]["stock"] = 0
        r = trust.verify_offer(self.first, REG, low, POLICY)
        self.assertIn("stale_inventory", [x["check"] for x in r["reasons"]])

    def test_tampered_offer_rejected(self):
        bad = copy.deepcopy(self.first)
        bad["items"][0]["unit_price"] -= 50
        self.assertFalse(trust.verify_offer(bad, REG, STORE, POLICY)["valid"])

    def test_after_sale_receipt_verifies_and_detects_changes(self):
        if self.accept is None:
            self.skipTest("no deal reached in this scripted negotiation")
        receipt = self.accept.get("receipt") or (self.accept.get("proof") or {}).get("receipt")
        self.assertIsNotNone(receipt)
        self.assertTrue(trust.verify_after_sale(receipt, REG, STORE, POLICY, self.deal)["valid"])
        self.assertFalse(trust.verify_after_sale(receipt, REG, STORE, POLICY, [dict(self.deal[0], unit_price=self.deal[0]["unit_price"] + 1)])["valid"])
        forged = copy.deepcopy(receipt)
        forged["total"] -= 10
        self.assertFalse(trust.verify_after_sale(forged, REG, STORE, POLICY)["valid"])
        self.assertFalse(trust.verify_after_sale(receipt, self.registry("revoked"), STORE, POLICY)["valid"])


class SeparateProcess(unittest.TestCase):
    def test_buyer_cli_runs_with_public_files_only(self):
        offers, _, _ = play("cli-1")
        d = Path(tempfile.mkdtemp())
        (d / "o.json").write_text(json.dumps(offers[0]))
        (d / "c.json").write_text(json.dumps([{k: v for k, v in r.items() if k != "cost"} for r in STORE.values()]))
        (d / "p.json").write_text(json.dumps(POLICY))
        base = [sys.executable, str(_ROOT / "verifier" / "buyer_cli.py"), "offer", str(d / "o.json"), "--registry",
                str(_ROOT / "verifier" / "key_registry.json"), "--catalogue", str(d / "c.json"), "--policy", str(d / "p.json")]
        r = subprocess.run(base, capture_output=True, text=True, cwd=str(d))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("cost", (d / "c.json").read_text())
        bad = json.loads((d / "o.json").read_text())
        bad["items"][0]["unit_price"] -= 100
        (d / "o.json").write_text(json.dumps(bad))
        r = subprocess.run(base, capture_output=True, text=True, cwd=str(d))
        self.assertEqual(r.returncode, 1)
        self.assertFalse(json.loads(r.stdout)["valid"])


if __name__ == "__main__":
    unittest.main()
