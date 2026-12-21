# Makes the Mirx icon: a shortcut that opens the pill with its buttons, with no terminal window.
#   powershell -ExecutionPolicy Bypass -File scripts\make_app_shortcut.ps1                 (on the Desktop)
#   powershell -ExecutionPolicy Bypass -File scripts\make_app_shortcut.ps1 -To "C:\some\folder"
param([string]$To = [Environment]::GetFolderPath('Desktop'), [string]$Name = 'Mirx')
$root = Split-Path $PSScriptRoot -Parent
$pyw = Join-Path $root '.venv\Scripts\pythonw.exe'
if (-not (Test-Path $pyw)) {
    Write-Host "There is no .venv in $root yet. Run the commands under 'Run it' in the README first."
    exit 1
}
if (-not (Test-Path $To)) { Write-Host "The folder $To does not exist."; exit 1 }
$lnk = Join-Path $To ($Name + '.lnk')
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
$s.TargetPath = $pyw
$s.Arguments = 'scripts\mirx_app.py'
$s.WorkingDirectory = $root
$s.IconLocation = (Join-Path $root 'assets\mirx_mirror.ico')
$s.Description = 'Mirx'
$s.Save()
Write-Host "Made $lnk. Double-click it, or drag it to the taskbar."
