# Independent multi-model buyer arena

`python research/v523/model_arena.py`. Every number here comes from LIVE runs: real API calls to the named model, no buyer turn replaced by the rule-based buyer. Mock rehearsals, runs with fallbacks and runs recorded before the LLM-buyer fix are listed but never counted. Both sellers play the same scenarios in every run, so comparisons are paired negotiation by negotiation.

**Counted live runs on the current `my_seller.py`: 0.** Every counted run below used an earlier seller build, so it says nothing about the submitted file. One command runs all families on the current seller: `llm\run_all_families.bat` (Groq key; resumable).

Target per family: 40 negotiations per personality x 5 personalities = 200 per seller.

## Status by planned model family

| family | status | models | negotiations per seller | seller version |
|---|---|---|---|---|
| OpenAI gpt-oss | **PARTIAL (40 of 200)** | `openai/gpt-oss-120b` | 40 | earlier build (older proof format) |
| Alibaba Qwen | **PENDING**: no valid live run yet | - | 0 | - |
| third independent family (optional) | **PENDING**: no valid live run yet | - | 0 | - |

## Results by family (live runs only)

### OpenAI gpt-oss

| metric | Official baseline | QuidCraft |
|---|---:|---:|
| Overall score | 48.2 | **53.1** |
| Deal rate | 65.0% | 65.0% |
| Margin retained (on deals) | 74.2% | 81.7% |
| Policy violations | 0 | 0 |
| Truthfulness violations | 0 | 0 |
| Deadlocks | 0 | 0 |
| Average rounds | 1.8 | 3.0 |

Paired difference (QuidCraft minus baseline, same scenario): **+4.4** points per negotiation, 95% bootstrap CI [+2.7, +6.4], sign-flip permutation p = 0.000; QuidCraft ahead in 19, behind in 0, level in 21 of 40.

| personality | n | baseline | QuidCraft | paired diff [95% CI] |
|---|---|---|---|---|
| llm_bundle | 8 | 55.9 | 57.9 | +2.2 [+1.0, +3.5] |
| llm_friendly | 8 | 62.8 | 63.1 | +0.4 [+0.0, +1.1] |
| llm_hard | 8 | 53.8 | 60.6 | +6.1 [+2.6, +9.3] |
| llm_manipulator | 8 | 26.0 | 31.0 | +5.0 [+1.5, +9.5] |
| llm_shapeshifter | 8 | 42.6 | 53.0 | +8.5 [+2.9, +14.0] |

Across 2 runs (different days / scenario seeds), QuidCraft minus baseline per run: +7.2, +4.1 (SD 1.5).

Buyer-model calls per run: live_groq_run2: 43 calls, 0 failures, mean 0.858 s, P95 1.206 s, tokens 15360/3368, cost None; live_groq_run3: 149 calls, 0 failures, mean 1.05 s, P95 2.475 s, tokens 58050/11730, cost None

## Every run found

| run | provider / model | family | seller version | ours | baseline | counted? |
|---|---|---|---|---|---|---|
| `live` | `openai` / `gemini-3.5-flash-lite` | Google Gemma/Gemini | earlier build (recorded before runs named their seller) | 30 | 30 | no: 1 buyer turns fell back to the rule-based buyer |
| `live_groq_run1` | `groq` / `openai/gpt-oss-120b` | OpenAI gpt-oss | before the LLM-buyer fix | 10 | 10 | no: recorded before the LLM-buyer fix |
| `live_groq_run2` | `groq` / `openai/gpt-oss-120b` | OpenAI gpt-oss | earlier build (older proof format) | 10 | 10 | yes |
| `live_groq_run3` | `groq` / `openai/gpt-oss-120b` | OpenAI gpt-oss | earlier build (older proof format) | 30 | 30 | yes |

Different families are independent model lineages (different developers and weights). Different sizes or endpoints of one lineage (e.g. gpt-oss-120b and gpt-oss-20b, or one model served by two providers) are NOT counted as independent.

To add a family: `llm\run_model_arena.bat qwen/qwen3.8-27b` (Windows) or `sh llm/run_model_arena.sh qwen/qwen3.8-27b`, then run this script again.
