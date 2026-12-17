# Stops everything scripts\demo.ps1 started (runners are asked to stop first so they close
# their own Chromium / Notepad / Calculator windows; servers are then terminated by pid).

$root = Split-Path -Parent $PSScriptRoot
$runs = Join-Path $root "runs"

Get-ChildItem $runs -Filter "stop_laptop-*.flag" -ErrorAction SilentlyContinue | ForEach-Object {
    Set-Content -Path $_.FullName -Value "stop" -Encoding ascii
}
Write-Host "Asked runners to stop (closing their own windows)..."
Start-Sleep -Seconds 6

$file = Join-Path $runs "demo_pids.json"
if (-not (Test-Path $file)) { Write-Host "No runs\demo_pids.json found; nothing to stop."; exit 0 }
foreach ($entry in Get-Content $file -Raw | ConvertFrom-Json) {
    $proc = Get-Process -Id $entry.pid -ErrorAction SilentlyContinue
    if ($proc) {
        Stop-Process -Id $entry.pid -Force -ErrorAction SilentlyContinue
        Write-Host ("  stopped {0} (pid {1})" -f $entry.name, $entry.pid)
    } else {
        Write-Host ("  already closed: {0}" -f $entry.name)
    }
}
Remove-Item $file -Force
Get-ChildItem $runs -Filter "stop_laptop-*.flag" -ErrorAction SilentlyContinue | Remove-Item -Force
Write-Host "Fleetdive demo stopped."
