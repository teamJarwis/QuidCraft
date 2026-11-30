"""Bundle intelligence in the competition seller. Run: python -m unittest test_combo_seller

my_seller.Seller attaches a signed `combo` side offer (one add-on, bigger combined discount) once the buyer has pushed
back twice. Checked: the offer itself never changes, every combo is policy-clean, more profitable and truthfully
stated, its proof verifies, a buyer that bids it is accepted, and the official run is unaffected."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", "verifier", "tests", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
_os.environ.setdefault("DESK_DATA_DIR", __import__("tempfile").mkdtemp(prefix="qc-test-data-"))
import copy, random, unittest
import buyers as B, harness as H, my_seller as M, verify_offer as V
from test_shared_core import independent_violations

STORE, POLICY = H.load_store(), H.load_policy()
PUB = V.load_public_key()


def play(config, n=120, seed=4):
    s, out = M.Seller(STORE, POLICY, config=config), []
    for sc in B.make_scenarios(STORE, POLICY, n, seed):
        out.append(H.run_negotiation(s, B.BUYERS[sc["buyer"]](sc, STORE, random.Random(sc["seed"])), STORE, POLICY, sc["id"]))
    return out


class ComboSeller(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.on, cls.off = play({"combo": True}), play({"combo": False})

    def test_offers_and_outcomes_are_identical_with_combos_on_or_off(self):
        for a, b in zip(self.on, self.off):
            strip = lambda t: [(m["from"], m.get("type"), m.get("items"), m.get("text")) for m in t]
            self.assertEqual(strip(a["transcript"]), strip(b["transcript"]))
            self.assertEqual(a["deal"], b["deal"])

    def test_every_combo_is_legal_profitable_truthful_and_verifies(self):
        seen = 0
        for res in self.on:
            for m in res["transcript"]:
                c = m.get("combo")
                if not c:
                    continue
                seen += 1
                self.assertEqual(independent_violations(c["items"]), [])
                base = {i["sku"]: i for i in m["items"]}
                self.assertTrue(set(base) < {i["sku"] for i in c["items"]})
                cost = lambda ls: sum(i["qty"] * STORE[i["sku"]]["cost"] for i in ls)
                total = lambda ls: sum(i["qty"] * i["unit_price"] for i in ls)
                self.assertGreaterEqual(total(c["items"]) - cost(c["items"]), 1.05 * (total(m["items"]) - cost(m["items"])) - 1e-6)
                lst = sum(i["qty"] * STORE[i["sku"]]["price"] for i in c["items"])
                self.assertLessEqual(c["discount_pct_at_least"], 100 * (lst - c["total"]) / lst)
                self.assertGreater((lst - c["total"]) / lst, 1 - total(m["items"]) / sum(i["qty"] * STORE[i["sku"]]["price"] for i in m["items"]))
                self.assertEqual(V.check_combo(m, STORE, POLICY, PUB), [])
                self.assertLess(m["round"], POLICY["max_rounds"])
        self.assertGreater(seen, 100)

    def test_a_tampered_combo_is_caught(self):
        m = next(m for r in self.on for m in r["transcript"] if m.get("combo"))
        bad = dict(m, combo=dict(m["combo"], items=[dict(i) for i in m["combo"]["items"]]))
        bad["combo"]["items"][0]["unit_price"] -= 100
        self.assertTrue(V.check_combo(bad, STORE, POLICY, PUB))
        overstated = dict(m, combo=dict(m["combo"], discount_pct_at_least=m["combo"]["discount_pct_at_least"] + 5))
        self.assertTrue(V.check_combo(overstated, STORE, POLICY, PUB))

    def test_buyer_bidding_the_combo_is_accepted_and_a_lower_one_is_not(self):
        sc = next(x for x in B.make_scenarios(STORE, POLICY, 60, 8) if x["buyer"] == "hard_bargainer")
        s = M.Seller(STORE, POLICY); s.start("hand")
        buyer = B.BUYERS["hard_bargainer"](sc, STORE, random.Random(sc["seed"]))
        msg, combo = buyer.open(), None
        for r in range(1, 9):
            out = s.respond(dict(msg, round=r))
            if out.get("combo"):
                combo = out["combo"]; break
            msg = buyer.respond(dict(out, round=r))
        self.assertIsNotNone(combo)
        fin = M.FinancialEngine(STORE, POLICY)
        low = [dict(i, unit_price=fin.floor(i["sku"])) for i in combo["items"]]
        s2 = copy.deepcopy(s)
        self.assertNotEqual(s.respond({"type": "counter", "items": low, "text": "", "round": r + 1})["type"], "accept")
        self.assertEqual(s2.respond({"type": "counter", "items": combo["items"], "text": "", "round": r + 1})["type"], "accept")

    def test_desk_and_seller_share_one_planner(self):
        import server as S
        self.assertIs(S.ComboPlanner, M.ComboPlanner)


if __name__ == "__main__":
    unittest.main()
