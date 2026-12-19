# N13: open a Paint window on a blank 1000x720 canvas at a fixed size in the right third of the
# screen, so a screen recorder can frame it. The canvas file lives in runs\story\ (runs/ only).
# Writes runs\story\window.json (pid + canvas) so the runner's agent can adopt this exact Paint window
# for story cards. Usage: powershell -ExecutionPolicy Bypass -File scripts\story_window.ps1 [-Canvas runs\story\canvas.png]
param([string]$Canvas = "")
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
if (-not $Canvas) { $Canvas = Join-Path $root "runs\story\canvas.png" }
$dir = Split-Path -Parent $Canvas
if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir | Out-Null }
if (-not (Test-Path $Canvas)) {
    Add-Type -AssemblyName System.Drawing
    $bmp = New-Object System.Drawing.Bitmap 1000, 720
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.Clear([System.Drawing.Color]::White)
    $bmp.Save($Canvas, [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose()
}
$proc = Start-Process mspaint.exe -ArgumentList "`"$Canvas`"" -PassThru
Add-Type -Namespace Mirx -Name Win -MemberDefinition @'
[DllImport("user32.dll")] public static extern bool MoveWindow(IntPtr hWnd, int X, int Y, int nWidth, int nHeight, bool bRepaint);
[DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
'@
Add-Type -AssemblyName System.Windows.Forms
$screen = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$width = [int]($screen.Width / 3)
$height = [int]($screen.Height * 0.8)
$x = $screen.Width - $width
$y = [int]($screen.Height * 0.08)
$marker = Join-Path (Split-Path -Parent $Canvas) "window.json"
for ($i = 0; $i -lt 40; $i++) {
    $p = Get-Process -Id $proc.Id -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
    if ($p) {
        [void][Mirx.Win]::MoveWindow($p.MainWindowHandle, $x, $y, $width, $height, $true)
        [void][Mirx.Win]::SetForegroundWindow($p.MainWindowHandle)
        @{ pid = $p.Id; canvas = $Canvas } | ConvertTo-Json | Set-Content -Path $marker -Encoding utf8
        Write-Output "Paint at x=$x y=$y ${width}x${height} on $Canvas (pid $($p.Id); marker $marker)"
        break
    }
    Start-Sleep -Milliseconds 250
}
