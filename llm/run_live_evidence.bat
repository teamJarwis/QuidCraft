@echo off
cd /d "%~dp0.."
if "%~1"=="" (
  echo Give one or more provider:model pairs, for example groq:openai/gpt-oss-120b anthropic:claude-sonnet-5-5
  exit /b 2
)
:next
if "%~1"=="" goto done
for /f "tokens=1,* delims=:" %%a in ("%~1") do (
  set P=%%a
  set M=%%b
)
setlocal enabledelayedexpansion
set TAG=!M:/=_!
set TAG=!TAG::=_!
python llm\run_llm_eval.py --engine-only --n 40 --workers 1 --buyer-provider !P! --buyer-model !M! --out reports\live_evidence_!TAG! || exit /b 1
endlocal
shift
goto next
:done
python research\live_evidence.py
echo.
echo Done. Read reports\live_evidence.md: the status says whether the evidence is conclusive or still a pilot, and why.
