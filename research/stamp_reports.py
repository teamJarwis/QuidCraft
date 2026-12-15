"""Put the build stamp under the title of every generated report, replacing an older stamp in place.

    python research/stamp_reports.py

Run after the generators (research/frozen_evidence.py calls it last). Reports whose generator is no longer in the
repository are marked as measured on an earlier build instead of being stamped with a build they did not come from."""
import re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "research"))
import build_info

GENERATED = ["reports/benchmark_report.md", "reports/manipulator_resistance_report.md", "reports/red_team_report.md",
             "reports/rupee_impact.md", "reports/latency.md", "reports/fairtrade_audit.md", "reports/property_tests.md",
             "reports/shape_shifter_heldout.md", "reports/tamper_demo.md", "reports/live_summary.md",
             "docs/canonical_evidence.md", "docs/benchmark_full.md"]
EARLIER = {}
STAMP = re.compile(r"^> (Build v[0-9.]+ · seller|Measured on an earlier build).*$", re.M)


def put(path, line):
    p = ROOT / path
    if not p.exists():
        return False
    raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    if STAMP.search(s):
        s = STAMP.sub(line, s, count=1)
    else:
        lines = s.split("\n")
        i = next((k for k, l in enumerate(lines) if l.startswith("# ")), -1)
        lines[i + 1:i + 1] = (["", line] if i >= 0 else [line, ""])
        s = "\n".join(lines)
    p.write_bytes(s.replace("\n", nl).encode("utf-8"))
    return True


def main():
    line = build_info.stamp()
    done = [f for f in GENERATED if put(f, line)]
    for f, what in EARLIER.items():
        put(f, f"> Measured on an earlier build ({what}); not regenerated for {build_info.version()}. "
               "Current figures: docs/canonical_evidence.md.")
    print(f"stamped {len(done)} reports with {build_info.version()} {build_info.seller_sha()[:16]}")


if __name__ == "__main__":
    main()
