# Stops everything scripts\demo.ps1 started on -Port (default 8765). Runners are asked to stop
# first so they close their own Chromium / Notepad windows; then every started process tree is
# ended by pid (the venv python.exe is a launcher, so its child must go too).
param([int]$Port = 8765)

$root = Split-Path -Parent $PSScriptRoot
$runs = Join-Path $root "runs"
$file = Join-Path $runs "demo_pids_$Port.json"
if (-not (Test-Path $file) -and $Port -eq 8765) { $file = Join-Path $runs "demo_pids.json" }   # older demo.ps1
if (-not (Test-Path $file)) { Write-Host "No pid file for port $Port; nothing to stop."; exit 0 }
$entries = @(Get-Content $file -Raw | ConvertFrom-Json | ForEach-Object { $_ })   # PS 5.1: unroll the array

$flags = @($entries | Where-Object { $_.flag } | ForEach-Object { $_.flag })
foreach ($f in $flags) { Set-Content -Path $f -Value "stop" -Encoding ascii }
if ($flags.Count) {
    Write-Host "Asked runners to stop (closing their own windows)..."
    for ($i = 0; $i -lt 40; $i++) {
        $alive = @($entries | Where-Object { $_.flag -and (Get-Process -Id $_.pid -ErrorAction SilentlyContinue) })
        if (-not $alive.Count) { break }
        Start-Sleep -Milliseconds 500
    }
}

foreach ($entry in $entries) {
    if (Get-Process -Id $entry.pid -ErrorAction SilentlyContinue) {
        & taskkill.exe /PID $entry.pid /T /F 2>$null | Out-Null
        Write-Host ("  stopped {0} (pid {1})" -f $entry.name, $entry.pid)
    } else {
        Write-Host ("  already closed: {0}" -f $entry.name)
    }
}
Remove-Item $file -Force
foreach ($f in $flags) { if (Test-Path $f) { Remove-Item $f -Force } }
Write-Host "Fleetdive demo stopped."
