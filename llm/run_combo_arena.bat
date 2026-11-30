@echo off
cd /d "%~dp0.."
set MODEL=%~1
if "%MODEL%"=="" (
  echo Usage: llm\run_combo_arena.bat MODEL [N per personality]
  exit /b 1
)
set N=%~2
if "%N%"=="" set N=40
set RUN=reports\live_combo_%MODEL:/=_%
if "%LLM_PROVIDER%"=="" set LLM_PROVIDER=groq
if "%LLM_PROVIDER%"=="groq" if "%GROQ_API_KEY%"=="" set /p GROQ_API_KEY=Paste your Groq API key:
python llm\run_llm_eval.py --engine-only --check-only --buyer-provider %LLM_PROVIDER% --buyer-model %MODEL% || exit /b 1
python llm\run_llm_eval.py --engine-only --skip-check --n %N% --seed 31 --workers 1 --buyer-provider %LLM_PROVIDER% --buyer-model %MODEL% --out %RUN% ^
  --engines "combo_off=research/v523/combo_arms.py:ComboOff,combo_on=research/v523/combo_arms.py:ComboOn" || exit /b 1
echo.
echo Done: %RUN%\report.md  (compare "engine combo_on" with "engine combo_off": same scenarios)
