<#
One recorded take of the picture book in Paint, start to finish:
  1. a dark backdrop behind Paint (so no other window shows between pages),
  2. OBS started recording and minimized (your own OBS profile and scene; nothing in OBS is changed),
  3. the book drawn in Paint (scripts\paint_book.py with the arguments you give),
  4. the recording stopped through OBS's own "Stop Recording" button (UI Automation, no mouse), OBS closed,
  5. the backdrop closed; the new video file and the book folder printed.

    powershell -ExecutionPolicy Bypass -File scripts\record_book.ps1 -BookArgs "--from runs\book\v3preview-212750 --frames"
    powershell -ExecutionPolicy Bypass -File scripts\record_book.ps1                       (a new story, planned by Nexus auto)

The raw OBS file carries whatever your OBS profile records (desktop sound and the microphone too): make the
time-lapse from it without sound. FIREWORKS_API_KEY must be in the environment or in .env for a new story.
#>
param(
    [string]$BookArgs = "--frames",
    [string]$Obs = "C:\Program Files\obs-studio\bin\64bit\obs64.exe",
    [string]$Title = "Help Is on the Way"
)
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
$py = Join-Path $repo ".venv\Scripts\python.exe"
$done = Join-Path $repo "runs\book\take.done"
New-Item -ItemType Directory -Force (Split-Path $done) | Out-Null
Remove-Item $done -ErrorAction SilentlyContinue
$videos = [Environment]::GetFolderPath("MyVideos")
$before = @(Get-ChildItem $videos -Filter *.mp4 -ErrorAction SilentlyContinue | ForEach-Object Name)

Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
Add-Type @"
using System; using System.Runtime.InteropServices;
public static class MirxWin { [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h); }
"@

Write-Output ("TAKE start " + (Get-Date -Format "HH:mm:ss"))
$back = Start-Process -PassThru -WindowStyle Hidden $py -ArgumentList "scripts\backdrop.py", "--title", "`"$Title`"", "--seconds", "1500", "--until", "`"$done`""
Start-Sleep -Milliseconds 1200

$obsProc = $null
if (Test-Path $Obs) {
    $obsProc = Start-Process -PassThru $Obs -WorkingDirectory (Split-Path $Obs) -ArgumentList "--startrecording", "--disable-shutdown-check", "--disable-updater", "--disable-missing-files-check"
    $t0 = Get-Date
    while (((Get-Date) - $t0).TotalSeconds -lt 40) {
        $obsProc.Refresh()
        if ($obsProc.MainWindowHandle -ne 0 -and $obsProc.MainWindowTitle -like "OBS*") { break }
        Start-Sleep -Milliseconds 500
    }
    Start-Sleep -Seconds 2
    for ($i = 0; $i -lt 8 -and -not [MirxWin]::IsIconic($obsProc.MainWindowHandle); $i++) {
        [MirxWin]::ShowWindow($obsProc.MainWindowHandle, 6) | Out-Null; Start-Sleep -Milliseconds 400
    }
    Write-Output ("OBS recording, minimized: " + [MirxWin]::IsIconic($obsProc.MainWindowHandle))
} else { Write-Output "OBS not found: drawing without a recording" }

$code = 1
try {
    $argList = @("scripts\paint_book.py") + ($BookArgs -split " " | Where-Object { $_ })
    & $py @argList 2>&1 | ForEach-Object { $l = [string]$_; if ($l -match "^(PAGE|SUMMARY|STORY|CAST)") { $l.Substring(0, [Math]::Min(420, $l.Length)) } }
    $code = $LASTEXITCODE
} finally {
    if ($obsProc -ne $null -and -not $obsProc.HasExited) {
        Start-Sleep -Seconds 2
        try {
            $root = [System.Windows.Automation.AutomationElement]::FromHandle($obsProc.MainWindowHandle)
            $cond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::NameProperty, "Stop Recording")
            $btn = $root.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $cond)
            if ($btn -ne $null) { $btn.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke(); Write-Output "OBS: Stop Recording invoked" }
            else { Write-Output "OBS: Stop Recording button not found (stop it by hand)" }
        } catch { Write-Output ("OBS stop failed: " + $_.Exception.Message) }
        Start-Sleep -Seconds 5
        $obsProc.CloseMainWindow() | Out-Null
        if (-not $obsProc.WaitForExit(15000)) { Write-Output "OBS is still open (close it by hand)" }
    }
    Set-Content -Path $done -Value "done"
    Start-Sleep -Seconds 1
    if ($back -ne $null -and -not $back.HasExited) { Stop-Process -Id $back.Id -Force -ErrorAction SilentlyContinue }
}
$new = Get-ChildItem $videos -Filter *.mp4 -ErrorAction SilentlyContinue | Where-Object { $before -notcontains $_.Name } | Sort-Object LastWriteTime | Select-Object -Last 1
if ($new) { Write-Output ("VIDEO " + $new.FullName + "  " + [Math]::Round($new.Length / 1MB, 1) + " MB") } else { Write-Output "VIDEO none found" }
Write-Output ("TAKE end " + (Get-Date -Format "HH:mm:ss") + "  exit " + $code)
exit $code
