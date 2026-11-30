"""research/shopper_study.py: criteria are checked as fixed in docs/shopper_study.md, and no data means no result.
The numbers below are TEST FIXTURES, not study results."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
_sys.path.insert(0, str(_ROOT / "research"))
import json, tempfile, unittest
import shopper_study as SS


def tx(status, lines=True, viol=0):
    return {"buyer": "live desk", "status": status, "rounds": 4, "lines": [{"sku": "S001"}] if lines else [],
            "discount": 0.1, "margin": 0.4, "policy_violations": viol, "truth_violations": 0}


class Study(unittest.TestCase):
    def run_study(self, rows, survey):
        with tempfile.TemporaryDirectory() as d:
            t, s, o = (_os.path.join(d, x) for x in ("tx.json", "s.csv", "out.md"))
            json.dump(rows, open(t, "w"))
            open(s, "w").write("participant,task,fair,clear,misled,use_again\n" + "\n".join(survey) + "\n")
            code = SS.main(["--tx", t, "--survey", s, "--out", o])
            return code, (open(o).read() if _os.path.exists(o) else "")

    def test_no_data_no_result(self):
        code, md = self.run_study([], [])
        self.assertEqual((code, md), (1, ""))

    def test_criteria_pass_and_fail_as_fixed(self):
        good = [tx("closed"), tx("closed"), tx("buyer_walked", lines=False)]
        code, md = self.run_study(good, ["p1,a,4,5,no,yes", "p2,b,4,4,no,yes", "p3,c,3,4,no,no"])
        self.assertEqual(code, 0)
        self.assertNotIn("FAIL", md)
        code, md = self.run_study(good + [tx("closed", viol=1)], ["p1,a,4,5,yes,yes"])
        self.assertIn("| Policy and truthfulness violations | 0 | FAIL |", md)
        self.assertIn("| Participants who say they were misled | 0 | FAIL |", md)

    def test_only_live_desk_negotiations_count(self):
        m = SS.metrics([tx("closed"), dict(tx("closed"), buyer="cooperative")], [])
        self.assertEqual(m["negotiations"], 1)


if __name__ == "__main__":
    unittest.main()
