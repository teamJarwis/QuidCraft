@echo off
cd /d "%~dp0.."
set N=%1
if "%N%"=="" set N=40
if "%GROQ_API_KEY%"=="" set /p GROQ_API_KEY=Paste your Groq API key: 
set LLM_PROVIDER=groq
call llm\run_model_arena.bat openai/gpt-oss-120b %N% reports\live_arena_gptoss_current || goto stopped
call llm\run_model_arena.bat qwen/qwen3.8-27b %N% reports\live_arena_qwen || goto stopped
call llm\run_model_arena.bat allam-2-7b %N% reports\live_arena_allam || goto stopped
python research\v523\live_calibration.py
python research\v523\model_arena.py
echo.
echo All families done. Results: reports\model_arena.md   Live calibration: reports\live_calibration.md
exit /b 0
:stopped
echo.
echo Stopped (usually the free tier's daily limit). Run the same command again later to continue.
exit /b 1
