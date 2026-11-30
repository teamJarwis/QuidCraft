#!/bin/sh
set -e
cd "$(dirname "$0")/.."
MODEL="$1"; [ -n "$MODEL" ] || { echo "Usage: sh llm/run_model_arena.sh MODEL [N] [run folder]"; exit 1; }
N="${2:-40}"
RUN="${3:-reports/live_arena_$(echo "$MODEL" | tr '/:' '__')}"
: "${LLM_PROVIDER:=groq}"; export LLM_PROVIDER
if [ "$LLM_PROVIDER" = groq ] && [ -z "$GROQ_API_KEY" ]; then printf "Paste your Groq API key: "; read -r GROQ_API_KEY; export GROQ_API_KEY; fi
python3 llm/run_llm_eval.py --engine-only --check-only --buyer-provider "$LLM_PROVIDER" --buyer-model "$MODEL"
python3 llm/run_llm_eval.py --engine-only --skip-check --n "$N" --seed 11 --workers 1 --buyer-provider "$LLM_PROVIDER" --buyer-model "$MODEL" --out "$RUN"
python3 research/v523/model_arena.py
echo "Done: $RUN/report.md   All families: reports/model_arena.md"
