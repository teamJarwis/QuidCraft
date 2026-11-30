"""Issue 5: build a clean submission zip.   python make_submission.py [out.zip]

Leaves out everything that is generated, private or not needed to reproduce the results:
  agent_matches*/ (experiment state: secret.json budgets, .pkl state), data/*.json (live-app inventory and sales),
  root-level transcripts*.jsonl (regenerate with --log), __pycache__, .env files, other zips.
Then scans every included text file for API-key shapes and refuses to write the zip if it finds one.
Nothing in the repository reads a key from a file: keys come only from environment variables (GROQ_API_KEY, ANTHROPIC_API_KEY, ...)."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import re, sys, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {"__pycache__", "agent_matches", "agent_matches2", ".git", "partial"}
SKIP_NAMES = {"secret.json", ".env"}
SKIP_SUFFIX = {".pkl", ".pickle", ".pyc", ".zip"}
KEY = re.compile(r"gsk_[A-Za-z0-9]{20,}|sk-ant-[A-Za-z0-9_-]{10,}|sk-[A-Za-z0-9]{32,}|AIza[0-9A-Za-z_-]{30,}|(?i:api[_-]?key)\s*[:=]\s*['\"][A-Za-z0-9_-]{20,}['\"]")


def wanted(p):
    rel = p.relative_to(ROOT)
    if any(part in SKIP_DIRS for part in rel.parts) or p.name in SKIP_NAMES or p.suffix in SKIP_SUFFIX:
        return False
    if rel.parts[0] == "data" and (p.suffix in (".json", ".db", ".tmp") or p.name.endswith((".db-wal", ".db-shm"))):
        return False
    if len(rel.parts) == 1 and rel.name.startswith("transcripts") and p.suffix == ".jsonl" and rel.name != "transcripts.jsonl":
        return False
    return p.is_file()


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT.parent / "quidcraft-submission.zip")
    files = sorted(p for p in ROOT.rglob("*") if wanted(p))
    bad = []
    for p in files:
        if p.suffix in {".py", ".md", ".json", ".jsonl", ".txt", ".csv", ".html", ".css", ".js", ".svg", ".bat", ".yml", ".yaml", ".env", ""}:
            for m in KEY.finditer(p.read_text(errors="ignore")):
                bad.append((str(p.relative_to(ROOT)), m.group(0)[:12] + "..."))
    if bad:
        sys.exit("refusing to build: possible API key in " + str(bad))
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        if not (ROOT / "data" / ".gitkeep").exists():
            z.writestr("quidcraft/data/.gitkeep", "")
        for p in files:
            z.write(p, "quidcraft/" + str(p.relative_to(ROOT)))
    print(f"{len(files)} files, {out.stat().st_size // 1024} KB -> {out}")


if __name__ == "__main__":
    main()
