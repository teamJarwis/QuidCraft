@echo off
cd /d "%~dp0.."
set N=%1
if "%N%"=="" set N=24
if "%ANTHROPIC_API_KEY%"=="" if "%OPENAI_API_KEY%"=="" set /p ANTHROPIC_API_KEY=Paste your Anthropic API key: 
python llm\run_llm_eval.py --engine-only --n %N% --workers 4 --price-in 3 --price-out 15 %2 %3 || exit /b 1
python research\make_docs.py
echo.
echo Done. Results: reports\live\report.md   Benchmark report updated: reports\benchmark_report.md
