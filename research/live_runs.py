"""Where recorded live LLM-buyer runs live: reports/live*, and reports/archive_previous_live_runs/live* (runs moved
there are still evidence; model_arena.py reports which seller version each one played). One place for every script."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "archive_previous_live_runs"


def run_dirs(reports=None):
    reports = Path(reports) if reports else ROOT / "reports"
    out = []
    for base in (reports, reports / ARCHIVE):
        if base.is_dir():
            out += [p for p in base.glob("live*") if p.is_dir() and (p / "transcripts.jsonl").exists()]
    return sorted(out, key=lambda p: p.name)


def find(name, reports=None):
    return next((p for p in run_dirs(reports) if p.name == name), None)
