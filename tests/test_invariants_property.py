"""Property-based invariants: random malformed negotiations never produce an unsafe offer or accept, and every saved
counterexample still passes.    python -m unittest test_invariants_property"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import unittest
import property_report as P


class Invariants(unittest.TestCase):
    def test_random_negotiations_never_break_an_invariant(self):
        r = P.run(300, 710000)
        self.assertEqual(r["failures"], [], r["failures"][:3])

    def test_saved_counterexamples_still_pass(self):
        for seed in P.regressions():
            fails, _ = P.one_case(seed)
            self.assertEqual(fails, [], seed)

    def test_independent_checker_flags_known_bad_lines(self):
        bad = [{"sku": "S004", "qty": 1, "unit_price": float("nan")}, {"sku": "S004", "qty": -1, "unit_price": 100},
               {"sku": "S999", "qty": 1, "unit_price": 100}, {"sku": "S004", "qty": 1, "unit_price": 1}]
        for line in bad:
            self.assertTrue(P.independent_violations([line]), line)
        self.assertTrue(P.independent_violations([]))


if __name__ == "__main__":
    unittest.main()
