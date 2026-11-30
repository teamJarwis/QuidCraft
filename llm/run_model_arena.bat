@echo off
cd /d "%~dp0.."
set MODEL=%~1
if "%MODEL%"=="" (
  echo Usage: llm\run_model_arena.bat MODEL [N per personality] [run folder]
  exit /b 1
)
set N=%~2
if "%N%"=="" set N=40
set RUN=%~3
if "%RUN%"=="" set RUN=reports\live_arena_%MODEL:/=_%
if "%LLM_PROVIDER%"=="" set LLM_PROVIDER=groq
if "%LLM_PROVIDER%"=="groq" if "%GROQ_API_KEY%"=="" set /p GROQ_API_KEY=Paste your Groq API key: 
python llm\run_llm_eval.py --engine-only --check-only --buyer-provider %LLM_PROVIDER% --buyer-model %MODEL% || exit /b 1
python llm\run_llm_eval.py --engine-only --skip-check --n %N% --seed 11 --workers 1 --buyer-provider %LLM_PROVIDER% --buyer-model %MODEL% --out %RUN% || exit /b 1
python research\v523\model_arena.py
echo.
echo Done: %RUN%\report.md   All families: reports\model_arena.md
echo A run counts only if "Buyer turns that fell back" is 0.
