@echo off
cd /d "%~dp0.."
set MODEL=%~1
if "%MODEL%"=="" (
  echo Usage: llm\run_activation_arena.bat MODEL [N per personality]
  exit /b 1
)
set N=%~2
if "%N%"=="" set N=40
set RUN=reports\live_activation_%MODEL:/=_%
if "%LLM_PROVIDER%"=="" set LLM_PROVIDER=groq
if "%LLM_PROVIDER%"=="groq" if "%GROQ_API_KEY%"=="" set /p GROQ_API_KEY=Paste your Groq API key:
set QC_BUYER_MODEL=%MODEL%
python llm\run_llm_eval.py --engine-only --check-only --buyer-provider %LLM_PROVIDER% --buyer-model %MODEL% || exit /b 1
python llm\run_llm_eval.py --engine-only --skip-check --n %N% --seed 23 --workers 1 --buyer-provider %LLM_PROVIDER% --buyer-model %MODEL% --out %RUN% ^
  --engines "deterministic=research/v523/oi_arms.py:Deterministic,calibrated_oi=research/v523/oi_arms.py:CalibratedOI,calibrated_oi_opening=research/v523/oi_arms.py:CalibratedOIOpening" || exit /b 1
python research\v523\oi_activation.py
echo.
echo Done: %RUN%\report.md   Activation decision: reports\oi_activation.md
