@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment is missing. See README.md.
  exit /b 1
)
if not exist "frontend\dist\index.html" (
  echo Frontend build is missing. See README.md.
  exit /b 1
)
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, jsonschema" >nul 2>&1
if errorlevel 1 (
  echo Backend dependencies are missing. See README.md.
  exit /b 1
)
echo AI Process Architect: http://127.0.0.1:8000
".venv\Scripts\python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
