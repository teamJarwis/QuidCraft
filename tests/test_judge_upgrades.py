"""Basket reconciliation, adaptive opening, live calibration and noise-adaptive negotiation."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("bots", "verifier", "research", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import json, random, unittest
import buyers as B, evaluate as E, harness as H, my_seller as M
import my_buyers as MB, wild_buyers as WB, reconcile_buyers as RB
import verify_offer as VO
import opponent_model as OM
from independent_verifier import IndependentOfferVerifier

S, P = H.load_store(), H.load_policy()
PUB = VO.load_public_key()


def seller(cfg=None):
    return type("X", (M.Seller,), {"__init__": lambda s, a, b, config=None, ledger=None: M.Seller.__init__(s, a, b, dict(cfg or {}))})


class BasketReconciliation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pool = {"bundler": RB.ALWAYS["bundler"], "shape_shifter": RB.ALWAYS["shape_shifter"]}
        cls.sc = B.make_scenarios(S, P, 120, 321, pool)
        cls.res, cls.trs, _ = E.run(seller({"keep_max": 1}), cls.sc, pool, S, P, 1)

    def test_main_offer_follows_the_buyer_after_one_keep_offer(self):
        _sys.path.insert(0, str(_Path(__file__).resolve().parent))
        import test_intelligence as TI
        n = 0
        for t in self.trs:
            TI.check_removed_items(self, t["transcript"], S)
            for m in t["transcript"]:
                if m["from"] == "seller" and m["type"] == "offer":
                    if m.get("alternative"):
                        n += 1
                        self.assertNotEqual(sorted((i["sku"], i["qty"]) for i in m["items"]),
                                            sorted((i["sku"], i["qty"]) for i in m["alternative"]["items"]))
                        self.assertEqual(m["alternative"]["kind"], "original_basket")
        self.assertGreater(n, 20)

    def test_alternative_is_legal_signed_and_independently_verified(self):
        v = IndependentOfferVerifier({k: {c: x for c, x in r.items() if c != "cost"} for k, r in S.items()}, P, PUB)
        g = M.PolicyGuard(S, P)
        for t in self.trs:
            for m in t["transcript"]:
                if m["from"] == "seller" and m.get("alternative"):
                    self.assertFalse(g.violations(m["alternative"]["items"]))
                    self.assertEqual(v.check_alternative(m), [])
                    bad = json.loads(json.dumps(m))
                    bad["alternative"]["items"][0]["unit_price"] -= 1
                    self.assertTrue(v.check_alternative(bad))
            self.assertTrue(v.verify_transcript(t["transcript"])["ok"])

    def test_no_violations_and_some_buyers_confirm(self):
        self.assertEqual(sum(r["policy_violations"] + r["truth_violations"] for r in self.res), 0)
        self.assertTrue(any(r["deal"] and len(r["deal"]) > 1 for r in self.res))

    def test_three_states_are_declared_and_separate(self):
        """State A (original request), B (current basket = main offer) and C (alternative) travel with every alternative,
        B always equals the main offer, C equals the alternative, and C is never merged into B."""
        n = 0
        key = lambda xs: sorted((i["sku"], i["qty"]) for i in xs)
        for t in self.trs:
            for m in t["transcript"]:
                alt = m.get("alternative") if m["from"] == "seller" else None
                if not alt:
                    continue
                n += 1
                st = alt["states"]
                self.assertTrue(alt["requires_confirmation"])
                self.assertEqual(alt["confirm"]["valid_for_round"], m["round"] + 1)
                self.assertEqual(key(st["B_current_basket"]), key(m["items"]))
                self.assertEqual(key(st["C_alternative_basket"]), key(alt["items"]))
                a = {i["sku"]: i["qty"] for i in st["A_original_request"]}
                for i in st["C_alternative_basket"]:
                    self.assertLessEqual(i["qty"], a.get(i["sku"], 0))
                self.assertTrue(st["removed_since_A"])
        self.assertGreater(n, 20)

    def test_alternative_earns_the_store_more_than_the_main_offer(self):
        cost = lambda xs: sum(i["qty"] * S[i["sku"]]["cost"] for i in xs)
        total = lambda xs: sum(i["qty"] * i["unit_price"] for i in xs)
        for t in self.trs:
            for m in t["transcript"]:
                if m["from"] == "seller" and m.get("alternative"):
                    alt = m["alternative"]["items"]
                    self.assertGreater(total(alt) - cost(alt), total(m["items"]) - cost(m["items"]))

    def test_confirmation_only_counts_in_the_very_next_turn(self):
        """A stale alternative must never be accepted: confirming it is only valid in the turn right after it was offered."""
        pool = {"shape_shifter": RB.ALWAYS["shape_shifter"]}
        for sc in B.make_scenarios(S, P, 60, 77, pool):
            s = M.Seller(S, P, {"keep_max": 1})
            s.start(sc["id"])
            buyer = pool["shape_shifter"](sc, S, random.Random(sc["seed"]))
            msg = dict(buyer.open(), round=1)
            for r in range(1, 11):
                out = s.respond(json.loads(json.dumps(dict(msg, round=r))))
                if out.get("alternative"):
                    lines = out["alternative"]["items"]
                    s.round = r + 1
                    self.assertTrue(s._alt_taken(lines))
                    s.round = r + 2
                    self.assertFalse(s._alt_taken(lines))
                    return
                if out["type"] != "offer":
                    break
                msg = buyer.respond(dict(out, round=r))
                if msg["type"] not in ("counter", "request"):
                    break
        self.fail("no alternative was offered in 60 shape-shifter negotiations")

    def test_official_buyers_score_identically_with_or_without_the_alternative(self):
        pool = dict(RB.BASE)
        sc = B.make_scenarios(S, P, 90, 55, pool)
        on = E.run(seller({"basket_alt": True}), sc, pool, S, P, 1)[0]
        off = E.run(seller({"basket_alt": False}), sc, pool, S, P, 1)[0]
        self.assertEqual([r["score"] for r in on], [r["score"] for r in off])

    def test_llm_style_buyers_choose_explicitly_and_never_see_removed_items_in_the_main_offer(self):
        pool = {"shape_shifter": RB.UNDERSTANDS["shape_shifter"]}
        sc = B.make_scenarios(S, P, 120, 91, pool)
        res, trs, _ = E.run(seller({"keep_max": 1}), sc, pool, S, P, 1)
        self.assertEqual(sum(r["policy_violations"] + r["truth_violations"] for r in res), 0)
        chose = sum(1 for t in trs for m in t["transcript"] if m["from"] == "buyer" and "I confirm the alternative" in (m.get("text") or ""))
        self.assertGreater(chose, 5)

    def test_text_mentions_the_option_without_numbers_once(self):
        for t in self.trs:
            said = [m["text"] for m in t["transcript"] if m["from"] == "seller" and "separate option" in (m.get("text") or "")]
            self.assertLessEqual(len(said), 1)


class AdaptiveOpening(unittest.TestCase):
    def test_policies_and_floor(self):
        o = M.AdaptiveOpeningStrategy({"opening": "aggressive"})
        self.assertEqual(o.stance(0.5, 0.7), 0.85)
        r = M.AdaptiveOpeningStrategy({"opening": "adaptive_raise", "opening_raise": 0.03, "opening_low": 0.85})
        self.assertEqual(r.revise(1.0, [0.50, 0.55], 0.7, 2), 0.85)
        self.assertEqual(r.revise(1.0, [0.50, 0.51], 0.7, 2), 1.0)
        self.assertEqual(r.revise(1.0, [0.70, 0.75], 0.7, 2), 1.0)

    def test_every_offer_stays_legal_against_early_leavers(self):
        pool = {"early_leaver": WB.EarlyLeaver}
        res, trs, _ = E.run(M.Seller, B.make_scenarios(S, P, 150, 77, pool), pool, S, P, 1)
        g = M.PolicyGuard(S, P)
        self.assertEqual(sum(r["policy_violations"] + r["truth_violations"] for r in res), 0)
        for t in trs:
            for m in t["transcript"]:
                if m["from"] == "seller" and m["type"] == "offer":
                    self.assertFalse(g.violations(m["items"]))

    def test_official_score_unchanged(self):
        res, _, _ = E.run(M.Seller, B.make_scenarios(S, P, 210, 0), B.BUYERS, S, P, 1)
        self.assertAlmostEqual(100 * sum(r["score"] for r in res) / len(res), 56.7, delta=0.05)


class LiveCalibration(unittest.TestCase):
    def test_fallback_without_enough_live_data_and_advisory_only(self):
        s = M.Seller(S, P)
        s.start("x")
        for r, f in ((1, .55), (2, .6), (3, .64), (4, .67)):
            s.respond({"type": "request" if r == 1 else "counter", "round": r, "items": [{"sku": "S004", "qty": 1, "unit_price": int(1049 * f)}]})
        _sys.path.insert(0, str(_ROOT / "research"))
        import opponent_model as OM
        lc = OM.LiveOpponentCalibrationEngine(OM.OpponentIntelligence()).predict(s, s.offer_ratio, 0.6)
        self.assertIsNotNone(lc)
        for k in ("p_accept", "p_exit"):
            self.assertTrue(0 < lc[k] < 1)
        self.assertIn(lc["accept_status"], ("calibrated", "fallback"))

    def test_the_seller_does_not_carry_the_opponent_model(self):
        src = (_ROOT / "my_seller.py").read_text(encoding="utf-8")
        for name in ("OpponentIntelligence", "LiveOpponentCalibrationEngine", "OI_MODEL", "LIVE_CAL", "opponent_model"):
            self.assertFalse(hasattr(M, name), name)
            self.assertNotIn(f"import {name}", src)

    def test_the_opponent_model_only_reads_a_seller(self):
        import copy
        _sys.path.insert(0, str(_ROOT / "research"))
        import opponent_model as OM
        s = M.Seller(S, P)
        s.start("r")
        for r, f in ((1, .55), (2, .6), (3, .64)):
            s.respond({"type": "request" if r == 1 else "counter", "round": r, "items": [{"sku": "S004", "qty": 1, "unit_price": int(1049 * f)}]})
        before = copy.deepcopy({k: v for k, v in vars(s).items() if isinstance(v, (int, float, str, list, dict, tuple, type(None)))})
        oi = OM.OpponentIntelligence()
        oi.p_accept(s, s.offer_ratio, 0.6); oi.p_exit(s, s.offer_ratio, 0.6)
        OM.LiveOpponentCalibrationEngine(oi).predict(s, s.offer_ratio, 0.6)
        after = {k: v for k, v in vars(s).items() if k in before}
        self.assertEqual(before, after)

    def test_recalibration_is_monotone(self):
        ab = [0.3, 0.8]
        _sys.path.insert(0, str(_ROOT / "research"))
        import opponent_model as OM
        ps = [OM.LiveOpponentCalibrationEngine._recal(p, ab) for p in (0.01, 0.1, 0.5, 0.9)]
        self.assertEqual(ps, sorted(ps))


def _fake_table(active=True, ab_a=(0.5, 1.0), ranges=None):
    """A LIVE_CAL-shaped table with one fully validated family (and optionally activated)."""
    good = {"n": 80, "pos": 12, "skill": 0.08, "lo": 0.01}
    fam = {"name": "Fam A", "accept": {"ab": list(ab_a), "status": "calibrated", "gate": good},
           "exit": {"ab": [0.4, 1.0], "status": "calibrated", "gate": good},
           "ranges": ranges if ranges is not None else {k: [-10, 10] for k in ("gap", "gap_w", "r", "n_bids", "open_vs_floor")}}
    other = dict(fam, name="Fam B", accept=dict(fam["accept"], ab=[-1.0, 1.0]))
    return {"families": {"Fam A": fam, "Fam B": other}, "pooled": fam, "ranges": {},
            "activation": {"Fam A": {"decision": "active" if active else "inactive"}, "Fam B": {"decision": "inactive"}}}


class ComboProtocol(unittest.TestCase):
    """The combo side offer declares itself (optional, needs confirmation, valid for the next turn only), and an
    independent-style buyer can understand and take it from those fields alone."""

    @classmethod
    def setUpClass(cls):
        import combo_buyers as CB
        cls.pool = dict(CB.COMBO_BUYERS_PROTOCOL)
        cls.sc = B.make_scenarios(S, P, 150, 606, cls.pool)
        cls.res, cls.trs, _ = E.run(M.Seller, cls.sc, cls.pool, S, P, 1)

    def test_combo_field_is_self_describing(self):
        n = 0
        for t in self.trs:
            for m in t["transcript"]:
                c = m.get("combo") if m["from"] == "seller" else None
                if c:
                    n += 1
                    self.assertTrue(c["optional"] and c["requires_confirmation"])
                    self.assertEqual(c["kind"], "combo_side_offer")
                    self.assertEqual(c["confirm"]["valid_for_round"], m["round"] + 1)
                    self.assertIn(c["adds"]["sku"], {i["sku"] for i in c["items"]})
        self.assertGreater(n, 10)

    def test_protocol_buyers_take_some_combos_voluntarily_and_legally(self):
        self.assertEqual(sum(r["policy_violations"] + r["truth_violations"] for r in self.res), 0)
        took = sum(1 for r, s in zip(self.res, self.sc) if r["deal"] and {i["sku"] for i in r["deal"]} - {i["sku"] for i in s["items"]})
        self.assertGreater(took, 0)
        self.assertLess(took, len(self.sc))

    def test_official_buyers_score_identically_with_combos_described_or_not(self):
        pool = dict(B.BUYERS)
        sc = B.make_scenarios(S, P, 60, 909, pool)
        a = E.run(seller({"combo": True}), sc, pool, S, P, 1)[0]
        b = E.run(seller({"combo": False}), sc, pool, S, P, 1)[0]
        self.assertEqual([r["score"] for r in a], [r["score"] for r in b])

    def test_a_stale_combo_is_not_accepted(self):
        s = M.Seller(S, P)
        s.combo = {"lines": [{"sku": "S001", "qty": 1, "unit_price": 100}]}
        s.combo_round = 3
        s.round = 4
        self.assertTrue(s._combo_taken([{"sku": "S001", "qty": 1, "unit_price": 100}]))
        s.round = 6
        self.assertFalse(s._combo_taken([{"sku": "S001", "qty": 1, "unit_price": 100}]))


class LiveCalibrationScoredPath(unittest.TestCase):
    """Model-specific maps, shift fallback, run-time gates, activation; never overriding pricing or policy."""

    def engine(self, table):
        return OM.LiveOpponentCalibrationEngine(OM.OpponentIntelligence(), table)

    def test_unknown_family_gets_no_map_and_never_borrows_the_pooled_one(self):
        e = self.engine(_fake_table())
        self.assertIsNone(e.entry("Some New Model"))
        ok, why = e.decision_allowed("Some New Model", {})
        self.assertFalse(ok)
        self.assertIn("no calibration map", why)

    def test_each_family_has_its_own_map(self):
        e = self.engine(_fake_table())
        self.assertNotAlmostEqual(e.recalibrated("accept", 0.2, "Fam A"), e.recalibrated("accept", 0.2, "Fam B"))

    def test_gates_are_rechecked_not_trusted_from_the_label(self):
        t = _fake_table()
        t["families"]["Fam A"]["accept"]["gate"] = {"n": 17, "pos": 1, "skill": 0.05, "lo": 0.04}
        self.assertFalse(OM.LiveOpponentCalibrationEngine.gate_ok(t["families"]["Fam A"]["accept"]))
        ok, why = self.engine(t).decision_allowed("Fam A", {})
        self.assertFalse(ok)
        self.assertIn("gates", why)
        for bad in ({"n": 80, "pos": 7, "skill": .1, "lo": .01}, {"n": 80, "pos": 12, "skill": -.01, "lo": .01},
                    {"n": 80, "pos": 12, "skill": .1, "lo": -.06}):
            self.assertFalse(OM.LiveOpponentCalibrationEngine.gate_ok({"status": "calibrated", "gate": bad}))

    def test_out_of_distribution_falls_back_and_names_the_features(self):
        e = self.engine(_fake_table(ranges={"r": [0.1, 0.3], "n_bids": [0.1, 0.4]}))
        self.assertTrue(e.decision_allowed("Fam A", {"r": 0.2, "n_bids": 0.2})[0])
        ok, why = e.decision_allowed("Fam A", {"r": 0.9, "n_bids": 0.2})
        self.assertFalse(ok)
        self.assertIn("out of distribution: r", why)

    def test_inactive_family_runs_exactly_the_deterministic_strategy(self):
        pool = dict(B.BUYERS)
        sc = B.make_scenarios(S, P, 60, 4242, pool)
        live = seller({"oi_hazard": True, "oi_final_gate": True, "buyer_family": "OpenAI gpt-oss"})
        plain = seller({})
        a, b = E.run(live, sc, pool, S, P, 1)[0], E.run(plain, sc, pool, S, P, 1)[0]
        self.assertEqual([r["score"] for r in a], [r["score"] for r in b])

    def test_even_when_active_it_never_overrides_pricing_or_policy(self):
        saved = OM.LIVE_CAL
        try:
            OM.LIVE_CAL = _fake_table(active=True)
            pool = dict(B.BUYERS)
            sc = B.make_scenarios(S, P, 60, 777, pool)
            res, trs, _ = E.run(seller({"oi_hazard": True, "oi_final_gate": True, "buyer_family": "Fam A"}), sc, pool, S, P, 1)
            self.assertEqual(sum(r["policy_violations"] + r["truth_violations"] for r in res), 0)
            g, fin = M.PolicyGuard(S, P), M.FinancialEngine(S, P)
            for t in trs:
                for m in t["transcript"]:
                    if m["from"] == "seller" and m["type"] == "offer":
                        self.assertFalse(g.violations(m["items"]))
                        for i in m["items"]:
                            self.assertGreaterEqual(i["unit_price"], fin.floor(i["sku"]))
        finally:
            OM.LIVE_CAL = saved


class NoiseAdaptive(unittest.TestCase):
    def test_classifies_only_with_evidence(self):
        n = M.NoiseAdaptiveNegotiator(M.CONFIG)
        smooth = [(r, 0.5 + 0.02 * r) for r in range(1, 9)]
        jitter = [(1, .50), (2, .60), (3, .45), (4, .62), (5, .47), (6, .64), (7, .50)]
        self.assertFalse(n.assess(smooth)["noisy"])
        self.assertFalse(n.assess(jitter[:3])["noisy"])
        a = n.assess(jitter)
        self.assertTrue(a["noisy"])
        self.assertGreaterEqual(a["robust_bid"], 0.60)

    def test_off_by_default_and_legal_when_on(self):
        self.assertFalse(M.CONFIG["noise_adaptive"])
        pool = {"noisy_walker": WB.NoisyWalker}
        res, trs, _ = E.run(seller({"noise_adaptive": True}), B.make_scenarios(S, P, 150, 99, pool), pool, S, P, 1)
        self.assertEqual(sum(r["policy_violations"] + r["truth_violations"] for r in res), 0)


if __name__ == "__main__":
    unittest.main()
