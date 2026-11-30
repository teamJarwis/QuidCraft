#!/bin/sh
set -e
cd "$(dirname "$0")/.."
N="${1:-40}"
export LLM_PROVIDER=groq
[ -n "$GROQ_API_KEY" ] || { printf "Paste your Groq API key: "; read -r GROQ_API_KEY; export GROQ_API_KEY; }
sh llm/run_model_arena.sh openai/gpt-oss-120b "$N" reports/live_arena_gptoss_current
sh llm/run_model_arena.sh qwen/qwen3.8-27b "$N" reports/live_arena_qwen
sh llm/run_model_arena.sh allam-2-7b "$N" reports/live_arena_allam
python3 research/v523/live_calibration.py
python3 research/v523/model_arena.py
echo "All families done: reports/model_arena.md, reports/live_calibration.md"
