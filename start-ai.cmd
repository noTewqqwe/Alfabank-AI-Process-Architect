@echo off
setlocal
cd /d "%~dp0"
set "OLLAMA_NO_CLOUD=1"
set "OLLAMA_HOST=127.0.0.1:11434"
set "OLLAMA_NUM_PARALLEL=1"
set "OLLAMA_MAX_LOADED_MODELS=1"
if exist ".tools\ollama\ollama.exe" (
  set "OLLAMA_EXE=%~dp0.tools\ollama\ollama.exe"
  set "OLLAMA_MODELS=%~dp0.tools\ollama-models"
) else (
  where ollama.exe >nul 2>&1
  if errorlevel 1 (
    echo Install Ollama and run: ollama pull qwen2.5:1.5b
    echo See README.md for local AI setup.
    exit /b 1
  )
  set "OLLAMA_EXE=ollama.exe"
)
"%OLLAMA_EXE%" list >nul 2>&1
if errorlevel 1 (
  powershell.exe -NoProfile -Command "Start-Process -FilePath $env:OLLAMA_EXE -ArgumentList 'serve' -WindowStyle Hidden"
)
echo Local AI: qwen2.5:1.5b. Model must already be downloaded.
call start.cmd
