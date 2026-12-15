@echo off
cd /d "%~dp0.."
set LLM_PROVIDER=groq
if "%GROQ_API_KEY%"=="" call :askkey
if "%LLM_MODEL%"=="" set LLM_MODEL=openai/gpt-oss-120b
echo Model: %LLM_MODEL%   (to change: set LLM_MODEL=qwen/qwen3.8-27b before running)
python llm\run_llm_eval.py --engine-only --check-only --buyer-provider groq --buyer-model %LLM_MODEL%
exit /b 0

:askkey
rem Read the key without showing it on screen (typed characters appear as *).
for /f "usebackq delims=" %%K in (`powershell -NoProfile -Command "$s = Read-Host 'Paste your Groq API key and press Enter (hidden)' -AsSecureString; [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))"`) do set "GROQ_API_KEY=%%K"
if not defined GROQ_API_KEY set /p GROQ_API_KEY=Paste your Groq API key and press Enter: 
exit /b 0
