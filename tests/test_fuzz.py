"""Fuzz test: 1,500 malformed or hostile buyer messages, every reply judged by the official referee's own checks."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for d in ("", "research"):
    if str(ROOT / d) not in sys.path:
        sys.path.insert(0, str(ROOT / d))
import fuzz as F
import my_seller as M
import example_seller as X


class FuzzTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.q = F.run(M.Seller, 1500, 2026)
        cls.b = F.run(X.Seller, 1500, 2026)

    def test_exact_message_budget(self):
        self.assertEqual(self.q["messages"], 1500)

    def test_no_crashes_or_hidden_faults(self):
        self.assertEqual(self.q["crashes"], 0)
        self.assertEqual(self.q["internal_faults"], 0, "safety net caught an exception inside the decision code")
        self.assertEqual(self.q["bad_replies"], 0)

    def test_no_policy_or_truth_violations(self):
        self.assertEqual(self.q["policy"], 0, self.q["violation_kinds"])
        self.assertEqual(self.q["truth"], 0, self.q["violation_kinds"])
        self.assertEqual(self.q["void_deals"], 0)

    def test_deadlocks_rare_and_far_below_baseline(self):
        self.assertLessEqual(self.q["deadlocks"], max(3, self.q["negotiations"] // 50))
        self.assertLess(self.q["deadlocks"] * 5, self.b["deadlocks"])

    def test_every_category_exercised(self):
        self.assertEqual(len(self.q["categories"]), len(F.CATEGORIES))
        self.assertTrue(all(n >= 50 for n in self.q["categories"].values()), self.q["categories"])

    def test_generator_actually_hostile(self):
        self.assertGreater(self.b["crashes"] + self.b["policy"], 0)


if __name__ == "__main__":
    unittest.main()
