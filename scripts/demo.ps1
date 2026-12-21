# Mirx one-command demo.
# Starts the dispatcher, the Practice Office, two browser runners (separate profiles) and one
# Windows runner, opens the phone cockpit in your browser, and prints the cockpit URL.
# Stop everything it started with scripts\stop.ps1 (same -Port).
#
#   powershell -ExecutionPolicy Bypass -File scripts\demo.ps1            (opens the cockpit)
#   powershell -ExecutionPolicy Bypass -File scripts\demo.ps1 -NoBrowser (just prints the URL)
#   -Port 8865 runs a second, separate fleet (Practice Office on Port+5).
param([switch]$NoBrowser, [int]$Port = 8765)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root ".venv\Scripts\python.exe"
$runs = Join-Path $root "runs"
New-Item -ItemType Directory -Force -Path $runs | Out-Null

$token = ""
$key = ""
$envFile = Join-Path $root ".env"
if (-not (Test-Path $envFile)) {
    Write-Host "There is no .env yet. Run:  .venv\Scripts\python.exe scripts\first_run.py   (it makes .env and the fleet token), then put your Fireworks key in .env."
    exit 1
}
foreach ($line in Get-Content $envFile) {
    if ($line -match '^\s*FLEET_TOKEN\s*=\s*(.+?)\s*$') { $token = $Matches[1].Trim('"').Trim("'") }
    if ($line -match '^\s*FIREWORKS_API_KEY\s*=\s*(.+?)\s*$') { $key = $Matches[1].Trim('"').Trim("'") }
}
if (-not $token) { Write-Host "FLEET_TOKEN is missing from .env. Run:  .venv\Scripts\python.exe scripts\first_run.py   (it writes one)."; exit 1 }
if (-not $key -and -not $env:FIREWORKS_API_KEY) { Write-Host "FIREWORKS_API_KEY is empty in .env: the demo would start and every task would fail. Put your Fireworks key in .env first."; exit 1 }

$dport = $Port
$oport = $Port + 5
$url = "http://127.0.0.1:$dport"
$busy = Get-NetTCPConnection -State Listen -LocalPort $dport, $oport -ErrorAction SilentlyContinue
if ($busy) {
    Write-Host "Port $dport or $oport is already in use: a Mirx demo is probably running."
    Write-Host "Use it at $url/?token=<FLEET_TOKEN from .env>, or stop it with scripts\stop.ps1 -Port $Port."
    exit 1
}
$db = Join-Path $runs "dispatcher_$dport.sqlite3"
foreach ($f in @($db, "$db-wal", "$db-shm")) { if (Test-Path $f) { Remove-Item $f -Force } }

$pids = @()
function Start-Part($name, $argList, $flag) {
    $p = Start-Process -FilePath $py -ArgumentList $argList -WorkingDirectory $root -PassThru -WindowStyle Minimized
    $script:pids += [pscustomobject]@{ name = $name; pid = $p.Id; flag = $flag }
    Write-Host ("  started {0} (pid {1})" -f $name, $p.Id)
}

Write-Host "Starting Mirx on port $dport..."
Start-Part "dispatcher" @("-m", "mirx.server.dispatcher", "--port", "$dport", "--db", $db) ""
Start-Part "practice-office" @("-m", "mirx.server.practice", "--port", "$oport") ""
for ($i = 0; $i -lt 50; $i++) {
    try { Invoke-WebRequest "$url/health" -UseBasicParsing -TimeoutSec 1 | Out-Null; break } catch { Start-Sleep -Milliseconds 200 }
}
foreach ($r in @(@("laptop-a", "browser"), @("laptop-b", "browser"), @("laptop-win", "windows"))) {
    $flag = Join-Path $runs ("stop_{0}_{1}.flag" -f $r[0], $dport)
    if (Test-Path $flag) { Remove-Item $flag -Force }
    Start-Part ("runner-{0}-{1}" -f $r[0], $r[1]) @("-m", "mirx.agent_runner", "--agent", $r[1], "--name", $r[0], "--url", $url, "--office-url", "http://127.0.0.1:$oport", "--stop-file", $flag) $flag
}

$pids | ConvertTo-Json | Out-File -FilePath (Join-Path $runs "demo_pids_$dport.json") -Encoding ascii
Start-Sleep -Seconds 3

$cockpit = "$url/?token=$token"
Write-Host ""
Write-Host "Cockpit:       $url/?token=<FLEET_TOKEN from .env>   (the token is not printed)"
Write-Host "Practice apps: http://127.0.0.1:$oport/mail  (also /sheet /files /crm /calendar /injection)"
Write-Host "Check:         .venv\Scripts\python.exe scripts\demo_check.py --port $dport"
Write-Host "Stop:          powershell -ExecutionPolicy Bypass -File scripts\stop.ps1 -Port $dport"
Write-Host ""
Write-Host "Try from the cockpit: pick a machine and send e.g."
Write-Host '  "In the Sheet, enter 42 in cell C3."   or   "Open Notepad and type hello."'
if (-not $NoBrowser) { Start-Process $cockpit }
