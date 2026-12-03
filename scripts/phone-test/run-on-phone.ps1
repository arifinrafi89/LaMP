# Install and run LaMP's app on an Android phone that adb can see (USB, or wireless debugging),
# talking to the server from start-server.ps1. Windows (PowerShell 5.1 or 7). Linux/macOS: run-on-phone.sh.
#
#   powershell -ExecutionPolicy Bypass -File scripts\phone-test\run-on-phone.ps1                          the only phone
#   powershell -ExecutionPolicy Bypass -File scripts\phone-test\run-on-phone.ps1 -Device 192.168.1.5:41234   pick one
#
# `adb reverse` makes the phone's 127.0.0.1:8000 reach this computer's 127.0.0.1:8000 over the
# adb connection, so the server is never open to the Wi-Fi and no firewall rule is needed.
param([string]$Device = '', [int]$Port = 8000)
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path

$Adb = $null
$candidates = @()
$sdks = @($env:ANDROID_HOME, $env:ANDROID_SDK_ROOT, (Join-Path $HOME 'Android/Sdk'), (Join-Path $HOME 'Library/Android/sdk'))
if ($env:LOCALAPPDATA) { $sdks += (Join-Path $env:LOCALAPPDATA 'Android\Sdk') }  # where Android Studio puts it on Windows
foreach ($sdk in $sdks) {
    if ($sdk) { $candidates += (Join-Path $sdk 'platform-tools\adb.exe'), (Join-Path $sdk 'platform-tools/adb') }
}
foreach ($c in $candidates) { if (Test-Path $c -PathType Leaf) { $Adb = $c; break } }
if (-not $Adb) { $cmd = Get-Command adb -ErrorAction SilentlyContinue; if ($cmd) { $Adb = $cmd.Source } }
if (-not $Adb) { Write-Host 'adb not found: install Android Studio, or set ANDROID_HOME to the Android SDK'; exit 1 }
if (-not (Get-Command flutter -ErrorAction SilentlyContinue)) {
    Write-Host 'flutter not found: install Flutter 3.50.1 and put its bin folder on PATH'; exit 1 }

& $Adb start-server *> $null
$devices = @(& $Adb devices | Select-Object -Skip 1 | ForEach-Object { $p = ($_ -split '\s+'); if ($p.Count -ge 2 -and $p[1] -eq 'device') { $p[0] } })
if ($Device) {
    if ($devices -notcontains $Device) { Write-Host "$Device isn't connected. adb sees:"; & $Adb devices; exit 1 }
} elseif ($devices.Count -eq 0) {
    Write-Host "No phone connected. See docs/ANDROID_TESTING.md, step 3, then check with: adb devices"; & $Adb devices; exit 1
} elseif ($devices.Count -gt 1) {
    Write-Host 'More than one phone: run it again with -Device and one of these ids:'; $devices; exit 1
} else { $Device = $devices[0] }

try { Invoke-RestMethod "http://127.0.0.1:$Port/api/v1/health" -TimeoutSec 5 | Out-Null }
catch { Write-Host "The server isn't running on port ${Port}: start scripts\phone-test\start-server.ps1 in another window first."; exit 1 }

& $Adb -s $Device reverse "tcp:$Port" "tcp:$Port" | Out-Null
Write-Host "== Phone ${Device}: its 127.0.0.1:$Port now reaches this computer's server"
Set-Location (Join-Path $Root 'mobile')
flutter pub get | Out-Null
flutter run -d $Device --dart-define="LAMP_API_URL=http://127.0.0.1:$Port/api/v1"
