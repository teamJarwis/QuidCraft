@echo off
cd /d "%~dp0.."
set N=%1
if "%N%"=="" set N=24
set LLM_PROVIDER=ollama
if "%OLLAMA_BASE_URL%"=="" if "%OLLAMA_API_KEY%"=="" set /p OLLAMA_API_KEY=Paste your Ollama API key: 
if "%LLM_MODEL%"=="" set /p LLM_MODEL=Ollama model name (for example gpt-oss:120b or kimi-k2.6): 
python llm\run_llm_eval.py --engine-only --n %N% --workers 2 --buyer-provider ollama --buyer-model %LLM_MODEL% %2 %3 || exit /b 1
python research\make_docs.py
echo.
echo Done. Results: reports\live\report.md   Benchmark report updated: reports\benchmark_report.md
echo Check "Buyer turns that fell back" in the report: it should be 0. If not, the report says why.
