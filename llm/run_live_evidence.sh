#!/bin/sh
cd "$(dirname "$0")/.." || exit 1
[ $# -ge 1 ] || { echo "Give one or more provider:model pairs"; exit 2; }
for pair in "$@"; do
  p="${pair%%:*}"; m="${pair#*:}"
  tag=$(printf '%s' "$m" | tr '/:' '__')
  python3 llm/run_llm_eval.py --engine-only --n 40 --workers 1 --buyer-provider "$p" --buyer-model "$m" --out "reports/live_evidence_$tag" || exit 1
done
python3 research/live_evidence.py
echo "Done. Read reports/live_evidence.md: the status says whether the evidence is conclusive or still a pilot, and why."
