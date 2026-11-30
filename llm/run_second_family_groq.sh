#!/bin/sh
cd "$(dirname "$0")/.." || exit 1
N=${1:-8}
: "${LLM_MODEL:=qwen/qwen3.8-27b}"
: "${RUN:=reports/live_groq_qwen_run1}"
[ -n "$GROQ_API_KEY" ] || { echo "Set GROQ_API_KEY first (console.groq.com/keys)"; exit 1; }
LLM_PROVIDER=groq python llm/run_llm_eval.py --engine-only --n "$N" --seed 11 --workers 1 \
  --buyer-provider groq --buyer-model "$LLM_MODEL" --out "$RUN" || exit 1
python research/live_summary.py && python research/make_docs.py
echo "Done. This run: $RUN/report.md   All live runs by model: reports/live_summary.md"
