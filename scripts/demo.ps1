# Fleetdive one-command demo.
# Starts the dispatcher, the Practice Office, two browser runners (separate profiles) and one
# Windows runner, opens the phone cockpit in your browser, and prints the cockpit URL.
# Stop everything it started with scripts\stop.ps1.
#
#   powershell -ExecutionPolicy Bypass -File scripts\demo.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root ".venv\Scripts\python.exe"
$runs = Join-Path $root "runs"
New-Item -ItemType Directory -Force -Path $runs | Out-Null

$token = ""
foreach ($line in Get-Content (Join-Path $root ".env")) {
    if ($line -match '^\s*FLEET_TOKEN\s*=\s*(.+?)\s*$') { $token = $Matches[1].Trim('"').Trim("'") }
}
if (-not $token) { Write-Host "FLEET_TOKEN is missing from .env (see .env.example)."; exit 1 }

$dport = 8765
$oport = 8770
$url = "http://127.0.0.1:$dport"
$db = Join-Path $runs "dispatcher.sqlite3"
if (Test-Path $db) { Remove-Item $db -Force }
Get-ChildItem $runs -Filter "stop_laptop-*.flag" -ErrorAction SilentlyContinue | Remove-Item -Force

$pids = @()
function Start-Part($name, $argList) {
    $p = Start-Process -FilePath $py -ArgumentList $argList -WorkingDirectory $root -PassThru -WindowStyle Minimized
    $script:pids += [pscustomobject]@{ name = $name; pid = $p.Id }
    Write-Host ("  started {0} (pid {1})" -f $name, $p.Id)
}

Write-Host "Starting Fleetdive..."
Start-Part "dispatcher" @("-m", "fleetdive.server.dispatcher", "--port", "$dport")
Start-Part "practice-office" @("-m", "fleetdive.server.practice", "--port", "$oport")
Start-Sleep -Seconds 2
Start-Part "runner-laptop-a-browser" @("-m", "fleetdive.agent_runner", "--agent", "browser", "--name", "laptop-a", "--url", $url, "--office-url", "http://127.0.0.1:$oport", "--stop-file", (Join-Path $runs "stop_laptop-a.flag"))
Start-Part "runner-laptop-b-browser" @("-m", "fleetdive.agent_runner", "--agent", "browser", "--name", "laptop-b", "--url", $url, "--office-url", "http://127.0.0.1:$oport", "--stop-file", (Join-Path $runs "stop_laptop-b.flag"))
Start-Part "runner-laptop-win-windows" @("-m", "fleetdive.agent_runner", "--agent", "windows", "--name", "laptop-win", "--url", $url, "--stop-file", (Join-Path $runs "stop_laptop-win.flag"))

$pids | ConvertTo-Json | Out-File -FilePath (Join-Path $runs "demo_pids.json") -Encoding ascii
Start-Sleep -Seconds 3

$cockpit = "$url/?token=$token"
Write-Host ""
Write-Host "Cockpit:       $cockpit"
Write-Host "Practice apps: http://127.0.0.1:$oport/mail  (also /sheet /files /crm /calendar /injection)"
Write-Host "Stop:          powershell -ExecutionPolicy Bypass -File scripts\stop.ps1"
Write-Host ""
Write-Host "Try from the cockpit: pick a machine and send e.g."
Write-Host '  "In the Sheet, enter 42 in cell C3."   or   "Open Calculator and compute 17 + 25."'
Start-Process $cockpit
