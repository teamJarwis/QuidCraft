"""The live-evidence gates: a run counts only with a matching seller hash, zero fallback turns, a real network and matched
scenarios; the confidence interval is paired and ordered.    python -m unittest test_live_evidence"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("research", "research/v523", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import unittest
import live_evidence as LE


def run(sha=None, fallbacks=0, transport="https", ours=("a", "b"), base=("a", "b")):
    return {"meta": {"seller_sha256": sha, "buyer_fallback_turns": fallbacks, "transport": transport},
            "ours": {k: {} for k in ours}, "base": {k: {} for k in base}}


class Gates(unittest.TestCase):
    def test_a_clean_matching_run_counts(self):
        self.assertEqual(LE.judge(run(sha=LE.SELLER_SHA)), [])

    def test_missing_or_different_hash_does_not_count(self):
        self.assertTrue(any("hash" in w for w in LE.judge(run(sha=None))))
        self.assertTrue(any("hash" in w for w in LE.judge(run(sha="0" * 64))))

    def test_fallback_turns_and_mock_transport_do_not_count(self):
        self.assertTrue(any("fell back" in w for w in LE.judge(run(sha=LE.SELLER_SHA, fallbacks=3))))
        self.assertTrue(any("mock" in w for w in LE.judge(run(sha=LE.SELLER_SHA, transport="mock"))))

    def test_mismatched_scenarios_do_not_count(self):
        self.assertTrue(any("same scenarios" in w for w in LE.judge(run(sha=LE.SELLER_SHA, base=("a", "c")))))

    def test_bootstrap_interval_is_ordered_and_contains_a_clear_effect(self):
        diffs = [4.0, 5.0, 6.0, 5.5, 4.5, 5.2, 4.8, 5.1] * 10
        lo, hi = LE.boot_ci(diffs, reps=2000)
        self.assertLess(lo, hi)
        self.assertTrue(4.5 < lo < hi < 5.7)

    def test_stats_summarise_a_run(self):
        rows = {i: {"deal": True, "margin_kept": 0.7, "score": 0.5, "policy_violations": 0, "truth_violations": 0, "deadlock": False} for i in range(4)}
        s = LE.stats(rows)
        self.assertEqual((s["n"], s["violations"], s["deadlocks"]), (4, 0, 0))
        self.assertAlmostEqual(s["score"], 50.0)


if __name__ == "__main__":
    unittest.main()
