@echo off
cd /d "%~dp0.."
set N=%1
if "%N%"=="" set N=24
set LLM_PROVIDER=groq
if "%GROQ_API_KEY%"=="" call :askkey
if "%LLM_MODEL%"=="" set LLM_MODEL=openai/gpt-oss-120b
python llm\run_llm_eval.py --engine-only --n %N% --workers 1 --buyer-provider groq --buyer-model %LLM_MODEL% %2 %3 || exit /b 1
python research\make_docs.py
echo.
echo Done. Results: reports\live\report.md   Benchmark report updated: reports\benchmark_report.md
echo Check "Buyer turns that fell back" in the report: it should be 0. If not, the report says why.
exit /b 0

:askkey
rem Read the key without showing it on screen (typed characters appear as *).
for /f "usebackq delims=" %%K in (`powershell -NoProfile -Command "$s = Read-Host 'Paste your Groq API key and press Enter (hidden)' -AsSecureString; [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))"`) do set "GROQ_API_KEY=%%K"
if not defined GROQ_API_KEY set /p GROQ_API_KEY=Paste your Groq API key and press Enter: 
exit /b 0
