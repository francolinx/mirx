# Restarts the coding CLI until the stop time, so a session that ends early is resumed.
#
# Usage (from the repository folder):
#   powershell -ExecutionPolicy Bypass -File scripts\run_overnight.ps1
#
# Before you run it, check two things with your CLI's own help (for example `claude --help`):
#   1. $CliCommand / $CliArgs below start it in non-interactive mode with a prompt.
#      The defaults assume `claude -p "<prompt>"`. Change them if your CLI differs.
#   2. Approval mode. An unattended run needs the CLI allowed to run commands without asking.
#      That setting is yours to choose; add its flag to $CliArgs. The agent is still bound by
#      AGENTS.md, but nothing will stop to ask you, so only use it in this folder.
#
# All state lives in PROGRESS.md, so each restart is a fresh session that resumes from it.

param(
    [string]$StopAt = "",
    [string]$CliCommand = "claude",
    [string[]]$CliArgs = @("-p"),
    [int]$PauseSeconds = 20
)

if (-not $StopAt) {
    # no stop time given: run until 8 AM the next morning (the overnight default)
    $now = Get-Date
    if ($now.Hour -lt 8) { $day = $now.Date } else { $day = $now.Date.AddDays(1) }
    $stop = $day.AddHours(8)
} else {
    $stop = [datetime]::Parse($StopAt)
}
if ($stop -le (Get-Date)) {
    Write-Host ("The stop time {0} is already in the past; give a future time with -StopAt 'YYYY-MM-DD HH:MM'." -f $stop.ToString('yyyy-MM-dd HH:mm'))
    exit 2
}
$log = Join-Path $PSScriptRoot "..\runs\overnight.log"
New-Item -ItemType Directory -Force -Path (Split-Path $log) | Out-Null

$prompt = "Read docs/fleet/HUB_PROMPT.md and follow it. Stop time: $($stop.ToString('dddd h:mm tt'))."

$run = 0
while ((Get-Date) -lt $stop) {
    $run++
    "[{0}] run {1} starting" -f (Get-Date -Format s), $run | Add-Content -Path $log -Encoding ascii
    & $CliCommand @CliArgs $prompt
    "[{0}] run {1} ended with exit code {2}" -f (Get-Date -Format s), $run, $LASTEXITCODE | Add-Content -Path $log -Encoding ascii
    Start-Sleep -Seconds $PauseSeconds
}
"[{0}] stop time reached after {1} runs" -f (Get-Date -Format s), $run | Add-Content -Path $log -Encoding ascii
