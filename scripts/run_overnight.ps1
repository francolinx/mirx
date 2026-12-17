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
    [string]$StopAt = "2026-12-17 12:00",
    [string]$CliCommand = "claude",
    [string[]]$CliArgs = @("-p"),
    [int]$PauseSeconds = 20
)

$stop = [datetime]::Parse($StopAt)
$log = Join-Path $PSScriptRoot "..\runs\overnight.log"
New-Item -ItemType Directory -Force -Path (Split-Path $log) | Out-Null

$prompt = @"
You are resuming unattended work in this folder. Read AGENTS.md, then PROGRESS.md, and continue from the first unfinished item in docs/BUILD_PLAN.md. If every package is done, run the next hardening cycle. Do not stop before the stop time in AGENTS.md. Never ask a question; log choices in DECISIONS.md.
"@

$run = 0
while ((Get-Date) -lt $stop) {
    $run++
    "[{0}] run {1} starting" -f (Get-Date -Format s), $run | Add-Content -Path $log -Encoding ascii
    & $CliCommand @CliArgs $prompt
    "[{0}] run {1} ended with exit code {2}" -f (Get-Date -Format s), $run, $LASTEXITCODE | Add-Content -Path $log -Encoding ascii
    Start-Sleep -Seconds $PauseSeconds
}
"[{0}] stop time reached after {1} runs" -f (Get-Date -Format s), $run | Add-Content -Path $log -Encoding ascii
