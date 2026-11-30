@echo off
cd /d "%~dp0.."
set LLM_PROVIDER=ollama
if "%OLLAMA_BASE_URL%"=="" if "%OLLAMA_API_KEY%"=="" set /p OLLAMA_API_KEY=Paste your Ollama API key: 
if "%LLM_MODEL%"=="" set /p LLM_MODEL=Ollama model name (for example gpt-oss:120b): 
python llm\run_llm_eval.py --engine-only --check-only --buyer-provider ollama --buyer-model %LLM_MODEL%
