"""Two sellers for the LIVE combo experiment (llm\\run_combo_arena.bat MODEL): identical in every way except whether
the optional combo side offer is sent. Same scenarios, model, seed and buyer personalities for both, so the paired
difference is the combo's effect on independent LLM buyers that can now read and voluntarily take it
(bots/llm_buyers.py: "accept_combo"). Primary negotiation quality is reported alongside, so a combo gain that cost
deals or margin on the main offer would show."""
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
import my_seller as M


def _arm(name, cfg):
    def __init__(self, store, policy, config=None, ledger=None):
        M.Seller.__init__(self, store, policy, dict(cfg, **(config or {})), ledger)
    return type(name, (M.Seller,), {"__init__": __init__})


ComboOff = _arm("ComboOff", {"combo": False})
ComboOn = _arm("ComboOn", {"combo": True, "bundle_opt": True})
