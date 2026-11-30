@echo off
cd /d "%~dp0.."
set N=%1
if "%N%"=="" set N=8
set LLM_PROVIDER=groq
if "%GROQ_API_KEY%"=="" set /p GROQ_API_KEY=Paste your Groq API key (from console.groq.com/keys): 
if "%LLM_MODEL%"=="" set LLM_MODEL=qwen/qwen3.8-27b
if "%RUN%"=="" set RUN=reports\live_groq_qwen_run1
python llm\run_llm_eval.py --engine-only --n %N% --seed 11 --workers 1 --buyer-provider groq --buyer-model %LLM_MODEL% --out %RUN% %2 %3 || exit /b 1
python research\live_summary.py
python research\make_docs.py
echo.
echo Done. This run: %RUN%\report.md    All live runs by model: reports\live_summary.md
echo "Buyer turns that fell back" must be 0 for the run to count in the totals.
