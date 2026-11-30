"""Calibrated per-round opponent model, moved out of my_seller.py in v5.31.

OpponentIntelligence: P(buyer accepts our offer at its next turn) and P(buyer leaves at its next turn), logistic plus
isotonic, fitted OFFLINE on bot buyers (research/v523/train_oi.py, TRAIN seeds 3000-3009; reports/oi_calibration.md).
LiveOpponentCalibrationEngine: per-model-family recalibration on recorded live LLM-buyer runs
(research/v523/live_calibration.py; reports/live_calibration.md).

Why it is not in the seller: three ways of letting it decide were tested on the current seller (an expected-value
gate on the final offer, a last-round rescue offer, and calibrated stopping). On DEV seeds the best added +0.06; on
HOLDOUT it added +0.01 with five extra deadlocks, and calibrated stopping lost early leavers 4 points
(reports/internal/early_leaver_dev_oi.txt, early_leaver_holdout_confirm_oi.txt). It reads a Seller's state
(bid_log, offer_hist, basket_events, ...) and never changes it, so it remains usable for analysis of any negotiation."""
import math
from my_seller import _sigmoid, _median, _robust_bid


OI_MODEL = {"acc": {"clip_hi": 0.995, "clip_lo": 0.005, "iso": [[0.005, 0.00841, 0.01326, 0.01531, 0.01639, 0.01816, 0.02057, 0.03267, 0.04656, 0.04903, 0.0654, 0.11876, 0.21058, 0.25577, 0.26942, 0.30042, 0.33399, 0.33966, 0.34756, 0.36378, 0.37735, 0.38121, 0.42031, 0.50391, 0.56203, 0.59512, 0.68933, 0.79909, 0.87966], [0.0, 0.00996, 0.0141, 0.0228, 0.02539, 0.03125, 0.03433, 0.03531, 0.04511, 0.04622, 0.06601, 0.11025, 0.11359, 0.16854, 0.17553, 0.17694, 0.22727, 0.23077, 0.26761, 0.32308, 0.33333, 0.4, 0.50746, 0.68908, 0.86957, 0.875, 0.88286, 0.90909, 0.96875]], "keys": ["bias", "gap", "gap_steps", "gap_pos", "gap_w", "gap_w_pos", "has_fit", "r", "stalling", "stagnant", "final", "shifted", "retreats", "noise", "final_x_noise"], "w": [-0.225268, -0.237436, -0.121355, -2.24739, -8.209131, 14.767748, 1.304815, -0.637527, -0.309311, -1.712374, 0.055019, -0.74827, 0.442051, -3.079401, 5.674147]}, "exit": {"clip_hi": 0.995, "clip_lo": 0.005, "iso": [[0.005, 0.00585, 0.00684, 0.00998, 0.0151, 0.02001, 0.02513, 0.0298, 0.03674, 0.07432, 0.13716, 0.1513, 0.15756, 0.17302, 0.18545, 0.20828, 0.25945, 0.32196, 0.49686, 0.66014], [0.0, 0.00479, 0.00597, 0.01095, 0.01855, 0.02447, 0.02801, 0.03363, 0.06087, 0.07598, 0.1087, 0.13333, 0.14286, 0.15625, 0.3, 0.40385, 0.44, 0.5, 0.66667, 1.0]], "keys": ["bias", "r", "r2", "final", "gap", "gap_w", "stagnant", "shifted", "basket_changes", "open_vs_floor", "flat", "n_bids"], "w": [-8.568741, 4.530674, -3.055347, 3.062984, -2.029992, 4.07705, 1.562686, -0.688846, 0.000519, 3.665499, 0.15309, 0.032899]}}


class OpponentIntelligence:
    """Evidence-based estimates about the buyer in front of us, built only from what it has done in THIS negotiation
    (its bids, the size and direction of its steps, repeated figures, basket changes, how long it has gone without
    moving) plus population-level patterns learned offline from completed negotiations with known outcomes.

    It never sees a buyer's private budget or intentions and does not pretend to: every estimate is a probability with
    a stated input, and with too little evidence it returns the model's population prior (conservative by design).

    It is ADVISORY. It never produces a price: the seller still prices every line through FinancialEngine and every
    outgoing offer through PolicyGuard. What it may change is a choice between options those layers have already made
    legal (accept / counter / final offer / walk away), via expected value."""

    ACC_KEYS = ("bias", "gap", "gap_steps", "gap_pos", "gap_w", "gap_w_pos", "has_fit", "r", "stalling", "stagnant",
                "final", "shifted", "retreats", "noise", "final_x_noise")
    EXIT_KEYS = ("bias", "r", "r2", "final", "gap", "gap_w", "stagnant", "shifted", "basket_changes", "open_vs_floor",
                 "flat", "n_bids")

    def __init__(self, model=None):
        self.model = model if model is not None else OI_MODEL

    @property
    def ready(self):
        return bool(self.model) and "acc" in self.model and "exit" in self.model

    @staticmethod
    def signals(s, floor_ratio):
        bids = [x for _, x in s.bid_log]
        steps = [b - a for a, b in zip(bids, bids[1:])]
        med = _median(steps) if steps else 0.0
        mad = _median([abs(x - med) for x in steps]) if steps else 0.0
        return {
            "bids": len(bids),
            "last_bid": bids[-1] if bids else None,
            "robust_bid": OpponentIntelligence.robust_bid(s),
            "concession_tendency": med,
            "instability": mad,
            "non_monotone": s.shifts,
            "stagnation": s.stagnant,
            "basket_changes": len(s.basket_events),
            "open_vs_floor": (s.first_ratio / floor_ratio) if (s.first_ratio and floor_ratio) else None,
            "price_sensitivity": OpponentIntelligence.sensitivity(s),
        }

    @staticmethod
    def robust_bid(s, k=3):
        """What the buyer has shown it will pay, robust to one unusually low (or high) bid: the median of its best k
        bids in the current approach, never above its best. For a monotone buyer this is close to its last bid; for
        one whose bids jitter it is not dragged down by a single dip."""
        bids = [x for _, x in s.bid_log]
        if not bids:
            return None
        top = sorted(bids)[-k:]
        return min(max(bids), _median(top))

    @staticmethod
    def sensitivity(s):
        """How much the buyer's next bid moved per unit our previous offer moved (None until both have moved)."""
        pts = []
        for (r1, b1), (r2, b2) in zip(s.bid_log, s.bid_log[1:]):
            o1, o2 = s.offer_hist.get(r1 - 1), s.offer_hist.get(r2 - 1)
            if o1 is not None and o2 is not None and o1 - o2 > 1e-4:
                pts.append((b2 - b1) / (o1 - o2))
        return _median(pts) if pts else None

    @staticmethod
    def features(s, offer_ratio, floor_ratio, rnd=None):
        rnd = s.round if rnd is None else rnd
        bids = [x for _, x in s.bid_log]
        last = bids[-1] if bids else (s.first_ratio if s.first_ratio is not None else floor_ratio)
        steps = [b - a for a, b in zip(bids, bids[1:])]
        scale = max(0.01, abs(_median(steps[-3:])) if steps else 0.04)
        gap = (offer_ratio - last) if offer_ratio is not None else 0.0
        r = rnd / max(1, s.max_rounds)
        fit = s._fit() if bids else None
        if fit:
            gw = offer_ratio - min(1.0, s._willing(fit, min(rnd + 1, s.max_rounds + 1))) if offer_ratio is not None else 0.0
        else:
            gw = gap - scale
        gw = max(-0.3, min(0.3, gw))
        gs = max(-5.0, min(10.0, gap / scale))
        med = _median(steps) if steps else 0.0
        noise = min(1.0, (_median([abs(x - med) for x in steps]) if steps else 0.0) / 0.05)
        return {
            "bias": 1.0,
            "gap": gap,
            "gap_steps": gs,
            "gap_pos": max(0.0, gs) / 5.0,
            "gap_w": gw,
            "gap_w_pos": max(0.0, gw),
            "has_fit": 1.0 if fit else 0.0,
            "r": r,
            "r2": r * r,
            "stalling": 1.0 if s._stalling() else 0.0,
            "stagnant": min(5, s.stagnant) / 5.0,
            "final": 1.0 if rnd >= s.max_rounds else 0.0,
            "shifted": 1.0 if s.shifts else 0.0,
            "retreats": min(4, s.shifts) / 4.0,
            "noise": noise,
            "final_x_noise": noise if rnd >= s.max_rounds else 0.0,
            "basket_changes": min(3, len(s.basket_events)) / 3.0,
            "open_vs_floor": min(1.5, (s.first_ratio / floor_ratio)) if (s.first_ratio and floor_ratio) else 1.0,
            "flat": min(3, s.flat) / 3.0,
            "n_bids": min(10, len(bids)) / 10.0,
        }

    def _p(self, which, f):
        m = self.model[which]
        z = sum(w * f.get(k, 0.0) for k, w in zip(m["keys"], m["w"]))
        p = _sigmoid(z)
        iso = m.get("iso")
        if iso:
            xs, ys = iso
            if p <= xs[0]:
                p = ys[0]
            elif p >= xs[-1]:
                p = ys[-1]
            else:
                k = next(i for i in range(1, len(xs)) if xs[i] >= p)
                t = (p - xs[k - 1]) / (xs[k] - xs[k - 1]) if xs[k] > xs[k - 1] else 0.0
                p = ys[k - 1] + t * (ys[k] - ys[k - 1])
        return min(m.get("clip_hi", 0.995), max(m.get("clip_lo", 0.005), p))

    def p_accept(self, s, offer_ratio, floor_ratio, rnd=None):
        """Probability the buyer accepts an offer at offer_ratio (share of list) at its next turn."""
        return self._p("acc", self.features(s, offer_ratio, floor_ratio, rnd))

    def p_exit(self, s, offer_ratio, floor_ratio, rnd=None):
        """Probability the buyer walks away at its next turn, given we make it this offer instead of closing."""
        return self._p("exit", self.features(s, offer_ratio, floor_ratio, rnd))

    def final_offer_ev(self, s, offer_ratio, floor_ratio, value_if_taken, deadlock_penalty):
        """Expected value of a last-round offer the buyer can only answer after the deadline: it accepts (value),
        walks (0) or counters, which leaves the negotiation unresolved (a deadlock, -deadlock_penalty).
        Walking away ourselves is worth exactly 0, so a final offer is made only when this is positive."""
        pa = self.p_accept(s, offer_ratio, floor_ratio)
        pe = self.p_exit(s, offer_ratio, floor_ratio)
        pc = max(0.0, 1.0 - pa - pe)
        return pa * value_if_taken - pc * deadlock_penalty, {"p_accept": round(pa, 3), "p_exit": round(pe, 3),
                                                              "p_counter": round(pc, 3)}


LIVE_CAL = {"activation": {"Alibaba Qwen": {"decision": "inactive"}, "OpenAI gpt-oss": {"decision": "inactive"}, "SDAIA ALLaM": {"decision": "inactive"}}, "families": {"OpenAI gpt-oss": {"accept": {"ab": [-0.39031, 1.42239], "gate": {"lo": 0.0486, "n": 17, "pos": 1, "skill": 0.0533}, "status": "fallback"}, "events": {"cal": 26, "holdout": 17, "train": 67}, "exit": {"ab": [0.0827, 0.54177], "gate": {"lo": -0.2036, "n": 17, "pos": 3, "skill": -0.0052}, "status": "fallback"}, "name": "OpenAI gpt-oss", "ranges": {"flat": [-0.0, 0.3333], "gap": [0.0004, 0.565], "gap_w": [-0.091, 0.3], "n_bids": [0.1, 0.7], "open_vs_floor": [0.5255, 1.2571], "r": [0.1, 0.7], "stagnant": [-0.0, 0.6]}}}, "pooled": {"accept": {"ab": [-0.39031, 1.42239], "gate": {"lo": 0.0486, "n": 17, "pos": 1, "skill": 0.0533}, "status": "fallback"}, "events": {"cal": 26, "holdout": 17, "train": 67}, "exit": {"ab": [0.0827, 0.54177], "gate": {"lo": -0.2036, "n": 17, "pos": 3, "skill": -0.0052}, "status": "fallback"}, "name": "OpenAI gpt-oss", "ranges": {"flat": [-0.0, 0.3333], "gap": [0.0004, 0.565], "gap_w": [-0.091, 0.3], "n_bids": [0.1, 0.7], "open_vs_floor": [0.5255, 1.2571], "r": [0.1, 0.7], "stagnant": [-0.0, 0.6]}}, "ranges": {"flat": [-0.0, 0.3333], "gap": [0.0004, 0.565], "gap_w": [-0.091, 0.3], "n_bids": [0.1, 0.7], "open_vs_floor": [0.5255, 1.2571], "r": [0.1, 0.7], "stagnant": [-0.0, 0.6]}}


class LiveOpponentCalibrationEngine:
    """Re-calibrates OpponentIntelligence for LIVE LLM buyers, per model family, and says when it cannot be trusted.

    For each family (and pooled) it holds a Platt recalibration of the bot-trained model's log-odds,
    p_live = sigmoid(a + b * logit(p_bot)), fitted on that family's TRAIN negotiations, checked on its CALIBRATION
    negotiations and scored once on its HOLDOUT negotiations (splits by negotiation, never by message). A family's
    status is 'calibrated' only if its holdout Brier skill is positive with enough events; otherwise 'fallback': the
    engine reports the bot-trained probability and flags it, and the existing strategy is all that runs.

    Distribution shift: the offline fit records how far live features drift from the bot data (population stability
    index); at run time `in_range()` flags a negotiation whose features fall outside the live training range.

    Four rules (v5.24):
      A. model-specific: every family has its OWN map and its own feature ranges. A family with no map gets no
         calibration at all; it never silently borrows the pooled or another family's map.
      B. distribution shift: a negotiation whose features fall outside that family's live training range is
         out-of-distribution; it is reported with the features that drifted and falls back.
      C. validation gates, re-checked here from the recorded holdout numbers (not just a status label):
         >= 60 holdout events, >= 8 positive labels, positive Brier skill, lower 95% bound above -0.05.
      D. activation: a DECISION may use the model only for a family whose untouched live runs showed a gain
         (research/v523/oi_activation.py writes LIVE_CAL["activation"]). Even then it only chooses between options
         FinancialEngine and PolicyGuard have already made legal; it never sets a price.
    Until all four hold, it is advisory only (Seller.predict_buyer() for the owner's dashboard) and the existing
    deterministic strategy decides."""

    GATE = {"min_events": 60, "min_pos": 8, "min_skill": 0.0, "min_lo": -0.05}

    def __init__(self, oi, table=None):
        self.oi, self.table = oi, table if table is not None else LIVE_CAL

    @property
    def ready(self):
        return bool(self.table) and self.oi.ready

    def entry(self, family=None):
        """The map for `family`. None/"pooled" asks for the pooled map explicitly; an unknown family gets nothing."""
        t = self.table or {}
        if family is None or family == "pooled":
            return t.get("pooled")
        return t.get("families", {}).get(family)

    @classmethod
    def gate_ok(cls, c):
        """Rule C, re-checked from the holdout statistics stored with the map."""
        g = (c or {}).get("gate") or {}
        return ((c or {}).get("status") == "calibrated" and g.get("n", 0) >= cls.GATE["min_events"]
                and g.get("pos", 0) >= cls.GATE["min_pos"] and g.get("skill", -1.0) > cls.GATE["min_skill"]
                and g.get("lo", -1.0) > cls.GATE["min_lo"])

    def shifted(self, f, family=None):
        """Rule B: the features outside this family's live training range (the family's own ranges when it has them)."""
        e = self.entry(family) or {}
        rng = e.get("ranges") or (self.table or {}).get("ranges", {})
        return sorted(k for k, (lo, hi) in rng.items() if not lo <= f.get(k, 0.0) <= hi)

    def decision_allowed(self, family, f):
        """(allowed, reason): may a negotiating decision use the live-calibrated model for this buyer right now?"""
        e = self.entry(family) if family not in (None, "pooled") else None
        if not e:
            return False, "no calibration map for this model family"
        for key in ("accept", "exit"):
            if not self.gate_ok(e.get(key)):
                return False, f"{key} model has not passed the validation gates"
        act = ((self.table or {}).get("activation") or {}).get(family) or {}
        if act.get("decision") != "active":
            return False, "not activated: no untouched live run has shown a gain"
        drift = self.shifted(f, family)
        if drift:
            return False, "out of distribution: " + ", ".join(drift)
        return True, "calibrated, validated and activated"

    def recalibrated(self, key, p, family):
        c = (self.entry(family) or {}).get(key) or {}
        return self._recal(p, c["ab"]) if self.gate_ok(c) and c.get("ab") else p

    @staticmethod
    def _recal(p, ab):
        p = min(0.999, max(0.001, p))
        return _sigmoid(ab[0] + ab[1] * math.log(p / (1 - p)))

    def in_range(self, f, family=None):
        return not self.shifted(f, family)

    def predict(self, s, offer_ratio, floor_ratio, family=None):
        e = self.entry(family)
        pa, pe = self.oi.p_accept(s, offer_ratio, floor_ratio), self.oi.p_exit(s, offer_ratio, floor_ratio)
        f = OpponentIntelligence.features(s, offer_ratio, floor_ratio)
        drift = self.shifted(f, family)
        out = {"family": (e or {}).get("name", "none"), "in_range": not drift, "shifted_features": drift,
               "bot_p_accept": round(pa, 3), "bot_p_exit": round(pe, 3)}
        for key, p in (("accept", pa), ("exit", pe)):
            c = (e or {}).get(key) or {}
            ok = self.gate_ok(c) and not drift
            out[f"p_{key}"] = round(self._recal(p, c["ab"]), 3) if ok else round(p, 3)
            out[f"{key}_status"] = "calibrated" if ok else "fallback"
        return out


class LiveCalibratedOI(OpponentIntelligence):
    """OpponentIntelligence whose probabilities pass through one family's validated live recalibration. Only built by
    Seller._decision_oi() once LiveOpponentCalibrationEngine.decision_allowed() said yes for this moment."""

    def __init__(self, base, engine, family):
        super().__init__(base.model)
        self.engine, self.family = engine, family

    def p_accept(self, s, offer_ratio, floor_ratio, rnd=None):
        return self.engine.recalibrated("accept", super().p_accept(s, offer_ratio, floor_ratio, rnd), self.family)

    def p_exit(self, s, offer_ratio, floor_ratio, rnd=None):
        return self.engine.recalibrated("exit", super().p_exit(s, offer_ratio, floor_ratio, rnd), self.family)
