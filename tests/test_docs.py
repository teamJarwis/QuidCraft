"""The documents agree with the generated evidence. Run: python -m unittest test_docs

Catches the two ways a submission loses credibility: an abstract over the limit, and a quoted figure that no longer
matches the file it came from (docs/evidence.md lists the sources)."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
_os.chdir(_ROOT)
import json, re, unittest

ABSTRACT = (_ROOT / "docs" / "abstract.md").read_text(encoding="utf-8")
README = (_ROOT / "README.md").read_text(encoding="utf-8")
NOTE = (_ROOT / "docs" / "architecture_note.md").read_text(encoding="utf-8")
BENCH = json.load(open(_ROOT / "benchmark.json"))["official_default_seed0"]


class Docs(unittest.TestCase):
    def test_abstract_is_under_500_words_however_counted(self):
        self.assertLessEqual(len(ABSTRACT.split()), 490)
        self.assertLessEqual(len([w for w in ABSTRACT.split() if re.search(r"\w", w)]), 490)

    def test_official_score_matches_benchmark(self):
        ours = f"{BENCH['mine']['score']:.1f}"
        base = f"{next(v for k, v in BENCH.items() if 'base' in k)['score']:.1f}"
        for doc in (ABSTRACT, README, NOTE):
            self.assertRegex(doc, re.escape(ours) + r"\D{1,15}" + re.escape(base))

    def test_latency_matches_its_report(self):
        lat = json.load(open(_ROOT / "reports" / "latency.json"))
        self.assertIn(f"{lat['turn_ms_median']} ms per turn", ABSTRACT)
        self.assertIn(f"{round(lat['check_ms_median'])} ms to check", ABSTRACT)

    def test_test_count_matches(self):
        n = unittest.defaultTestLoader.discover(str(_ROOT / "tests")).countTestCases()
        for doc in (ABSTRACT, NOTE):
            self.assertIn(f"{n} ", doc.replace("CI tests", " ").replace("tests in CI", " "))

    def test_no_live_claim_without_a_run(self):
        if not any((_ROOT / "reports").glob("live_attack*/report.md")):
            self.assertNotRegex(ABSTRACT.lower(), r"live llm red team")
        if not any((_ROOT / "reports").glob("live*/transcripts.jsonl")):
            self.assertIn("No live LLM-buyer run is recorded", ABSTRACT)   # no live claim without a recorded run
        elif not any((_ROOT / "reports").glob("live_*qwen*/report.md")):
            self.assertIn("One model family so far", ABSTRACT)

    def test_rupee_figures_match_their_report(self):
        r = json.load(open(_ROOT / "reports" / "rupee_impact.json"))
        o, m = r["official_seed0"], r["seeds_0_19"]
        lakh = lambda x: f"₹{x / 1e5:.2f} lakh"
        self.assertIn(lakh(o["quidcraft"]["profit"]), ABSTRACT)
        self.assertIn(lakh(o["baseline"]["profit"]), ABSTRACT)
        self.assertIn(f"{round(o['extra_profit_pct'])}% more", ABSTRACT)
        self.assertIn(f"about ₹{round(m['extra_profit_per_1000'] / 1e5)} lakh more profit per 1,000 negotiations "
                      f"(+{round(m['extra_profit_pct'])}%)", ABSTRACT)

    def test_architecture_pdf_is_one_page(self):
        pdf = _ROOT / "docs" / "architecture_note.pdf"
        self.assertTrue(pdf.exists())
        self.assertEqual(len(re.findall(rb"/Type\s*/Page[^s]", pdf.read_bytes())), 1)


if __name__ == "__main__":
    unittest.main()
