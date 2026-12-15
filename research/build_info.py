"""One place for the build every file reports: the version in VERSION and the SHA-256 of the submitted seller.

    python research/build_info.py          # prints the version and the seller hash

Reports, the desk's banner and the web page all read these, and tests/test_build_consistency.py fails if any of them
falls out of step, so a figure can always be traced to the exact build that produced it."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def version():
    return "v" + (ROOT / "VERSION").read_text(encoding="utf-8").strip()


def seller_sha():
    return hashlib.sha256((ROOT / "my_seller.py").read_bytes()).hexdigest()


def stamp(date=None):
    """The line every generated report carries under its title."""
    import datetime
    d = date or datetime.date.today().isoformat()
    return f"> Build {version()} · seller `my_seller.py` SHA-256 `{seller_sha()[:16]}` · generated {d}"


if __name__ == "__main__":
    print(version(), seller_sha())
