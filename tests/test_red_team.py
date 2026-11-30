"""Every attack in research/red_team.py must stay defended. Run: python -m unittest discover -s tests"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("research", "verifier", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
import unittest
import red_team as R


class RedTeam(unittest.TestCase):
    def test_every_attack_is_defended(self):
        self.assertGreaterEqual(len(R.ATTACKS), 50)
        for k, a in enumerate(R.ATTACKS, 1):
            r = R.play(R.M.Seller, a)
            ctl = R.play(R.M.Seller, a, R.NEUTRAL) if a["control"] else None
            failed = [name for name, ok in R.judge(a, r, ctl) if not ok]
            self.assertEqual(failed, [], f"attack {k}: {a['name']}")


if __name__ == "__main__":
    unittest.main()
