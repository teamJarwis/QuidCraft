# Live LLM-buyer runs

Every buyer move came from the named model through its provider's API. Same scenarios for both sellers within a run (seed 11), so the comparison is matched negotiation by negotiation. Scores are the official evaluator's per-negotiation scores. A run with any buyer turn that fell back to the rule-based buyer is listed but left out of the totals.

| Run | Buyer model | Negotiations per seller | Our score | Baseline | Our deals | Baseline deals | Our margin kept | Baseline margin kept | Violations (ours) | Deadlocks (ours) | Possible deals we lost | Signed offers verified | Fallback turns |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `live` | `openai / gemini-3.5-flash-lite` | 30 | 46.9 | 42.9 | 19 | 19 | 74% | 68% | 0 | 0 | 0 | 102 of 102 | 1 |
| `live_activation_openai_gpt-oss-120b` | `groq / openai/gpt-oss-120b` | 600 | 47.6 | 42.2 | 435 | 145 | 66% | 60% | 0 | 0 | 0 | 4786 of 4786 | 7131 |
| `live_arena_allam` | `groq / allam-2-7b` | 200 | 49.4 | 42.8 | 137 | 143 | 72% | 61% | 0 | 1 | 6 | 1038 of 1038 | 2319 |
| `live_groq_run2` | `groq / openai/gpt-oss-120b` | 10 | 57.4 | 50.1 | 7 | 7 | 82% | 72% | 0 | 0 | 0 | 24 of 24 | 0 |
| `live_groq_run3` | `groq / openai/gpt-oss-120b` | 30 | 51.7 | 47.6 | 19 | 19 | 82% | 75% | 0 | 0 | 0 | 80 of 80 | 0 |

## Totals by buyer model (runs with 0 fallback turns; pilots unless the seller hash matches the frozen file)

| Buyer model | Negotiations per seller | Our score | Baseline | Our deals | Baseline deals | Violations (ours) | Deadlocks (ours) |
|---|---|---|---|---|---|---|---|
| `groq / openai/gpt-oss-120b` | 40 | **53.1** | 48.2 | 26 | 26 | 0 | 0 |

Only one model family has a complete live run so far. A second, matched one takes one command with the same free Groq key: `llm\run_second_family_groq.bat` (Windows) or `sh llm/run_second_family_groq.sh`. It writes `reports/live_groq_qwen_run1/`, which this summary picks up automatically.

The deals both sellers miss are buyers whose limit is below the store's legal minimum: no compliant deal exists.

Reproduce: `llm\run_live_benchmark_groq.bat 6` (Windows) or `python llm/run_llm_eval.py --engine-only --n 6` with `GROQ_API_KEY` set, then `python research/live_summary.py`.
