"""One build, reported the same everywhere: VERSION, the desk banner, the web page and every generated report."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "research"))
import build_info      # noqa: E402
import stamp_reports   # noqa: E402


class BuildConsistency(unittest.TestCase):
    def test_version_file_is_a_plain_number(self):
        self.assertRegex((ROOT / "VERSION").read_text(encoding="utf-8").strip(), r"^\d+\.\d+$")

    def test_server_banner_reads_version(self):
        src = (ROOT / "app" / "server.py").read_text(encoding="utf-8")
        self.assertIn('ROOT / "VERSION"', src)
        self.assertIsNone(re.search(r'BUILD = "v\d', src), "BUILD must come from VERSION, not a typed number")

    def test_web_page_meta_matches(self):
        for page in ("index.html", "judge.html"):
            html = (ROOT / "app" / page).read_text(encoding="utf-8")
            self.assertIn(f'<meta name="build" content="{build_info.version()}">', html, page)

    def test_every_generated_report_carries_this_build(self):
        want = f"Build {build_info.version()} · seller `my_seller.py` SHA-256 `{build_info.seller_sha()[:16]}`"
        for rel in stamp_reports.GENERATED:
            p = ROOT / rel
            if p.exists():
                self.assertIn(want, p.read_text(encoding="utf-8"), f"{rel} is not stamped with the current build")

    def test_no_old_build_numbers_in_live_files(self):
        old = re.compile(r"\bv5\.\d+\b")
        for rel in ["README.md", "app/server.py", "app/index.html", "docs/abstract.md", "docs/architecture_note.md"]:
            self.assertIsNone(old.search((ROOT / rel).read_text(encoding="utf-8")), f"old build number in {rel}")


if __name__ == "__main__":
    unittest.main()
