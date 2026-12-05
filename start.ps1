# Run a prepared build from the repository root, no activation required.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.venv/Scripts/python.exe')) {
    throw 'Create .venv and install backend/requirements.txt; see README.md.'
}
if (-not (Test-Path -LiteralPath 'frontend/dist/index.html')) {
    throw 'Build frontend first: cd frontend; npm ci; npm run build. See README.md.'
}
Write-Host 'AI Process Architect: http://127.0.0.1:8000'
& '.venv/Scripts/python.exe' -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
