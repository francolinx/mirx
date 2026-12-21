# Night launcher for the hub (Windows laptop).
#
# Usage, from the repository folder:
#   powershell -ExecutionPolicy Bypass -File scripts\night.ps1
#
# What it does:
#   1. Proves the builder can act unattended (it must create runs\smoke_ok.txt). If it cannot,
#      it says so and falls back to one ordinary session, which does not restart by itself.
#   2. Starts the builder on its overnight orders and starts it again whenever it exits,
#      until 8 AM local time or until the file runs\STOP exists.
#   While it runs it asks Windows to stay awake with the screen on. Closing the window ends that.
#   It cannot stop the sleep that closing the lid causes: leave the lid open.
# Stop it: press Ctrl+C in this window, or create the file runs\STOP from another one.

param([string]$Role = "hub")

$ErrorActionPreference = "Continue"
New-Item -ItemType Directory -Force -Path "runs" | Out-Null
Remove-Item "runs\STOP" -ErrorAction SilentlyContinue
$log = "runs\night_$Role.log"
$builderLog = "runs\night_${Role}_builder.log"

function Say([string]$message) {
    $line = "[night $Role] " + (Get-Date -Format "yyyy-MM-dd HH:mm:ss") + "  " + $message
    Write-Host $line
    Add-Content -Path $log -Value $line -Encoding ascii
}

# Ask Windows to stay awake with the screen on for as long as this window runs.
# 2147483651 = ES_CONTINUOUS + ES_SYSTEM_REQUIRED + ES_DISPLAY_REQUIRED.
try {
    Add-Type -Namespace Mirx -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);' -ErrorAction Stop
    [void][Mirx.Power]::SetThreadExecutionState([uint32]2147483651)
    Say "stay-awake request set (system and screen)"
} catch {
    Say "could not set the stay-awake request; the laptop may sleep if its own settings allow it"
}

if (-not (Get-Command claude -ErrorAction SilentlyContinue)) {
    Say "FAILED: the claude command was not found in this window."
    exit 1
}

$prompt = "Read docs/fleet/OVERNIGHT.md and docs/fleet/OVERNIGHT_HUB.md and follow them until the stop time. Start now."

Remove-Item "runs\smoke_ok.txt" -ErrorAction SilentlyContinue
Say "smoke check: asking the builder to write one file with nobody approving"
claude -p "Create the file runs/smoke_ok.txt containing the single word ok. Then run the command: git log -1 --oneline and show its output." --permission-mode auto
if (-not (Test-Path "runs\smoke_ok.txt")) {
    Say "SMOKE CHECK FAILED: the builder could not write a file unattended."
    Say "Falling back to one ordinary session. It works, but it will NOT restart by itself. Tell Claude in the chat that this happened."
    claude $prompt --permission-mode auto
    exit 1
}
Say "smoke check passed"

$n = 0
$stopAt = (Get-Date).Date.AddHours(8)
if ($stopAt -le (Get-Date)) { $stopAt = $stopAt.AddDays(1) }
Say "night loop will stop at $($stopAt.ToString('yyyy-MM-dd HH:mm')) or when runs\STOP exists"
while ((-not (Test-Path "runs\STOP")) -and ((Get-Date) -lt $stopAt)) {
    $n++
    $start = Get-Date
    Say "launch $n"
    claude -p $prompt --permission-mode auto --verbose 2>&1 | ForEach-Object { "$_" } | Tee-Object -Append -FilePath $builderLog
    $mins = [int]((Get-Date) - $start).TotalMinutes
    Say "builder exited after $mins min"
    if ($mins -lt 2) {
        Say "short run: waiting 2 minutes before the next launch"
        Start-Sleep -Seconds 120
    } else {
        Start-Sleep -Seconds 15
    }
}
Say "night loop ended (8 AM or runs\STOP)"
