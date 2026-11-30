# Live LLM-buyer evidence

Seller under test: `my_seller.py`, SHA-256 `d933aba4d0e783d5f90b146ea71fc8730b0b710f26342ac18bb66323e120fc6f`.

**Status: PILOT, not conclusive.** A run counts only if its recorded seller hash equals the hash above, no buyer turn fell back to the scripted buyer, both sellers played the same scenarios and the transport was a real network.

## Gates

| gate | met |
|---|---|
| at least 200 negotiations per seller for every counted buyer model | NO |
| at least 2 independent model families | NO |
| zero fallback buyer turns in every counted run | NO |
| identical scenarios for QuidCraft and the baseline | NO |
| seller code hash recorded and equal to the current file in every counted run | NO |
| zero policy and truthfulness violations | NO |

## Counted runs by buyer model

No run qualifies yet. Run `llm\run_live_evidence.bat` (or `sh llm/run_live_evidence.sh`) with your own keys, then this script again.

## Runs found and why each does or does not count

| folder | buyer model | negotiations per seller | counts | reason |
|---|---|---:|---|---|
| `reports/live` | `openai / gemini-3.5-flash-lite` | 30 | no | no seller hash recorded; 1 buyer turns fell back to the scripted buyer |
| `reports/live_activation_openai_gpt-oss-120b` | `groq / openai/gpt-oss-120b` | 200 | no | no seller hash recorded; 7131 buyer turns fell back to the scripted buyer |
| `reports/live_arena_allam` | `groq / allam-2-7b` | 200 | no | no seller hash recorded; 2319 buyer turns fell back to the scripted buyer |

Older runs recorded before the harness stored a seller hash have no `results.json` and are not listed; they are not evidence about this file.
