# LaMP's server on this computer, for testing the app on an Android phone (docs/ANDROID_TESTING.md).
# Windows (PowerShell 5.1 or 7). Linux and macOS: start-server.sh.
#
#   powershell -ExecutionPolicy Bypass -File scripts\phone-test\start-server.ps1           start it
#   powershell -ExecutionPolicy Bypass -File scripts\phone-test\start-server.ps1 -Fresh    empty database
#
# Test mode only: the Applink mock (every code is 123456, nothing is sent or charged), recorded
# AI answers (no OpenAI calls), and a throwaway SQLite database in .phone-test\. It listens on
# 127.0.0.1 only; the phone reaches it through `adb reverse` (run-on-phone.ps1), not the Wi-Fi.
param([switch]$Fresh, [int]$Port = 8000)
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$Work = Join-Path $Root '.phone-test'
New-Item -ItemType Directory -Force -Path $Work | Out-Null

function Test-Python([string[]]$cmd) {
    try {
        $exe, $rest = $cmd
        & $exe @rest -c 'import sys; sys.exit(sys.version_info < (3, 12))' 2>$null
        return $LASTEXITCODE -eq 0
    } catch { return $false }
}
$Py = $null
foreach ($c in @(@('py', '-3.14'), @('py', '-3.13'), @('py', '-3.12'), @('python3'), @('python'))) {
    if (Get-Command $c[0] -ErrorAction SilentlyContinue) { if (Test-Python $c) { $Py = $c; break } }
}
if (-not $Py) { Write-Host 'Python 3.12 or later is needed: https://www.python.org/downloads/'; exit 1 }

$VenvPy = Join-Path $Work 'venv\Scripts\python.exe'
if (-not (Test-Path $VenvPy)) { $VenvPy = Join-Path $Work 'venv/bin/python' }  # PowerShell on Linux/macOS
if (-not (Test-Path $VenvPy)) {
    Write-Host '== First run: setting up Python packages in .phone-test\venv (a few minutes)'
    $exe, $rest = $Py
    & $exe @rest -m venv (Join-Path $Work 'venv')
    $VenvPy = Join-Path $Work 'venv\Scripts\python.exe'
    if (-not (Test-Path $VenvPy)) { $VenvPy = Join-Path $Work 'venv/bin/python' }
}
& $VenvPy -m pip install -q --disable-pip-version-check -e (Join-Path $Root 'backend')
if ($LASTEXITCODE -ne 0) { exit 1 }

$Db = Join-Path $Work 'lamp.db'
if ($Fresh -and (Test-Path $Db)) { Remove-Item $Db; Write-Host '== Starting with an empty database' }

$env:DATABASE_URL = 'sqlite:///' + ($Db -replace '\\', '/')
$env:DEV_MODE = 'true'; $env:APPLINK_MODE = 'mock'; $env:LLM_MODE = 'replay'
$env:DEMO_ENABLED = 'true'
if (-not $env:DEMO_CODE) { $env:DEMO_CODE = 'lamp-demo' }
Set-Location (Join-Path $Root 'backend')
$out = & $VenvPy -m alembic upgrade heads 2>&1
if ($LASTEXITCODE -ne 0) { $out | Write-Host; Write-Host 'The database migration failed: run it again with -Fresh'; exit 1 }
Write-Host "== LaMP server on http://127.0.0.1:$Port (Ctrl+C stops it)"
Write-Host "   Sign-in code for any number: 123456 · demo shop code: $($env:DEMO_CODE)"
& $VenvPy -m uvicorn app.main:app --host 127.0.0.1 --port $Port
