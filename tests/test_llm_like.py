"""LLM-buyer behaviour seen live (reports/live_groq_run1): the seller must keep these buyers, not lose them by holding out."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("research", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
import statistics, unittest
import buyers as B, evaluate as E, harness as H
import example_seller as X, llm_like_buyers as LL, my_seller as M
import replay_live as R

ST, PO = H.load_store(), H.load_policy()


class LLMLike(unittest.TestCase):
    def test_beats_the_baseline_on_llm_like_buyers(self):
        sc = B.make_scenarios(ST, PO, 200, 7, LL.BUYERS)
        ours, _, _ = E.run(M.Seller, sc, LL.BUYERS, ST, PO)
        base, _, _ = E.run(X.Seller, sc, LL.BUYERS, ST, PO)
        self.assertGreater(statistics.mean(r["score"] for r in ours), statistics.mean(r["score"] for r in base))
        self.assertEqual(sum(r["policy_violations"] + r["truth_violations"] for r in ours), 0)

    def test_patient_mode_costs_nothing_on_llm_like_buyers(self):
        sc = B.make_scenarios(ST, PO, 400, 0, LL.BUYERS)
        ours, _, _ = E.run(M.Seller, sc, LL.BUYERS, ST, PO)
        self.assertGreaterEqual(E.summarise(ours)["score"], 56.29 - 0.01)

    def test_replayed_live_groq_run_beats_the_recorded_baseline(self):
        import live_runs
        new, base = R.main(str(live_runs.find("live_groq_run1") / "transcripts.jsonl"))
        self.assertGreater(new, base)


if __name__ == "__main__":
    unittest.main()
