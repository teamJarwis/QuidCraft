"""The three sellers compared by the opponent-intelligence activation experiment (research/v523/oi_activation.py).

  Deterministic     the existing rule-based strategy: no opponent-intelligence switch, conservative opening.
  CalibratedOI      the same, plus the opponent-intelligence decisions (exit-risk stopping, final-offer gate). For a
                    live buyer the model family is read from QC_BUYER_MODEL and every such decision goes through
                    LiveOpponentCalibrationEngine.decision_allowed(): own map, gates passed, activated, features in range.
                    Otherwise that decision falls back to the deterministic rule.
  CalibratedOIOpening  CalibratedOI plus the adaptive opening (AdaptiveOpeningStrategy, "adaptive_raise").

v5.31 note: the seller no longer carries opponent-intelligence decisions (they moved to research/opponent_model.py and are
unused), so the oi_* settings below have no effect and arms 2 and 3 currently play like arm 1.
Prices are always set by FinancialEngine and checked by PolicyGuard in every arm.
Live use: llm\\run_activation_arena.bat MODEL   (plays all three arms and the baseline on the same scenarios)."""
import os, sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
for _d in ("", "research/v523"):
    if str(_ROOT / _d) not in sys.path:
        sys.path.insert(0, str(_ROOT / _d))
import my_seller as M

OI = {"oi_hazard": True, "oi_final_gate": True}


def _family():
    model = os.environ.get("QC_BUYER_MODEL")
    if not model:
        return None
    from model_arena import family
    return family(model)


def _arm(name, cfg):
    def __init__(self, store, policy, config=None, ledger=None):
        c = dict(cfg)
        if c.pop("_live_family", False):
            c["buyer_family"] = _family()
        M.Seller.__init__(self, store, policy, dict(c, **(config or {})), ledger)
    return type(name, (M.Seller,), {"__init__": __init__})


Deterministic = _arm("Deterministic", {"opening": "conservative"})
CalibratedOI = _arm("CalibratedOI", dict(OI, opening="conservative", _live_family=True))
CalibratedOIOpening = _arm("CalibratedOIOpening", dict(OI, opening="adaptive_raise", _live_family=True))
ARMS = {"deterministic": Deterministic, "calibrated_oi": CalibratedOI, "calibrated_oi_opening": CalibratedOIOpening}
