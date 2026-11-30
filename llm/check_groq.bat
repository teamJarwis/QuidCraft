@echo off
cd /d "%~dp0.."
set LLM_PROVIDER=groq
if "%GROQ_API_KEY%"=="" set /p GROQ_API_KEY=Paste your Groq API key (from console.groq.com/keys): 
if "%LLM_MODEL%"=="" set LLM_MODEL=openai/gpt-oss-120b
echo Model: %LLM_MODEL%   (to change: set LLM_MODEL=llama-3.3-70b-versatile before running)
python llm\run_llm_eval.py --engine-only --check-only --buyer-provider groq --buyer-model %LLM_MODEL%
