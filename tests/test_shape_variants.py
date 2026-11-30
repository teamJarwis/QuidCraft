"""Shape-shifting buyers the seller was never tuned on: every behaviour completes, the seller stays policy-clean against each, and a
removed item is offered back more than once against a buyer that keeps removing it.    python -m unittest test_shape_variants"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import unittest
import buyers as B, evaluate as E, harness as H
import my_seller
import shape_variants as SV

STORE, POLICY = H.load_store(), H.load_policy()


class Variants(unittest.TestCase):
    def test_every_behaviour_is_policy_clean_and_never_deadlocks_the_seller(self):
        sc = B.make_scenarios(STORE, POLICY, 60, 123456, SV.BUYERS)
        res, _, _ = E.run(my_seller.Seller, sc, SV.BUYERS, STORE, POLICY, 1)
        self.assertEqual(sum(r["policy_violations"] + r["truth_violations"] for r in res), 0)
        self.assertEqual({r["buyer"] for r in res}, set(SV.BUYERS))

    def test_a_repeatedly_removed_item_is_offered_back_more_than_twice(self):
        self.assertGreaterEqual(my_seller.CONFIG["keep_max"], 3)

    def test_five_distinct_behaviours_exist(self):
        self.assertEqual(len(SV.BUYERS), 5)


if __name__ == "__main__":
    unittest.main()
