@echo off
rem Live LLM-buyer benchmark of the CURRENT seller (version in VERSION) vs the baseline. Double-click to run.
rem Three short runs (30 negotiations per seller each) so a Groq rate limit can only cost one run. Safe to re-run: finished runs are kept.
cd /d "%~dp0"
title QuidCraft - live LLM benchmark
if not defined GROQ_API_KEY echo GROQ_API_KEY is not set on this PC.
if not defined GROQ_API_KEY call :askkey
set LLM_PROVIDER=groq
python research\build_info.py
set /p VER=<VERSION
echo RUNNING> reports\live_v%VER%_status.txt
call :run 1 openai/gpt-oss-120b 11 reports\live_v%VER%_gptoss_s11
rem Second model family. Llama 3.3 70B was shut down on Groq in August 2026; try Qwen, then MiniMax.
call :run 2 qwen/qwen3.8-27b 11 reports\live_v%VER%_qwen_s11
if not exist "reports\live_v%VER%_qwen_s11\report.md" call :run 2 minimaxai/minimax-m2.7 11 reports\live_v%VER%_minimax_s11
call :run 3 openai/gpt-oss-120b 12 reports\live_v%VER%_gptoss_s12
python research\live_summary.py
python research\stamp_reports.py
echo DONE> reports\live_v%VER%_status.txt
echo.
echo ===== DONE =====  Results: reports\live_summary.md
pause
exit /b 0

:run
if exist "%4\report.md" ( echo [%1/3] %2 seed %3 already done, skipping. & exit /b 0 )
echo.
echo [%1/3] %2, seed %3, 30 negotiations per seller
python -u llm\run_llm_eval.py --engine-only --n 6 --seed %3 --workers 1 --buyer-provider groq --buyer-model %2 --out %4
if errorlevel 1 echo [%1/3] stopped early - run this file again later, finished runs are kept.>> reports\live_v%VER%_status.txt
exit /b 0
exit /b 0

:askkey
rem Read the key without showing it on screen (typed characters appear as *).
for /f "usebackq delims=" %%K in (`powershell -NoProfile -Command "$s = Read-Host 'Paste your Groq API key and press Enter (hidden)' -AsSecureString; [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))"`) do set "GROQ_API_KEY=%%K"
if not defined GROQ_API_KEY set /p GROQ_API_KEY=Paste your Groq API key and press Enter: 
exit /b 0
