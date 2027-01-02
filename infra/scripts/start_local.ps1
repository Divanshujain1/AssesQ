# Owner: P1 - One-command local startup script for Windows
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
$python = Join-Path $repo "backend/.venv/Scripts/python.exe"
if (-not (Test-Path $python)) { $python = "python" }
Set-Location (Join-Path $repo "backend")
$env:LLM_MOCK = if ($env:LLM_MOCK) { $env:LLM_MOCK } else { "true" }
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

