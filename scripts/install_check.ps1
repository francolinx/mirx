# Clean-install check (H10): from a fresh clone to a passing check.
#
#   powershell -ExecutionPolicy Bypass -File scripts\install_check.ps1 [-Port 8870] [-EnvFile path\to\.env] [-SkipDemo]
#
# Steps, each printed as PASS or FAIL:
#   1. python on PATH is 3.11+; create .venv (if missing)
#   2. install the package with its extras (dev, llm, server, browser, windows, frames) and the Chromium browser
#   3. .env present (copied from -EnvFile, or from the parent repo's .env when this is a clone under runs\, or from .env.example); no FLEET_TOKEN -> demo steps skipped
#   4. the three README commands' test command: .venv\Scripts\python.exe -m pytest -q
#   5. start the demo on a spare port (scripts\demo.ps1 -NoBrowser -Port <Port>)
#   6. scripts\demo_check.py --port <Port>
#   7. stop it (scripts\stop.ps1 -Port <Port>)
# Exit code 0 only if every step passed. Port 8765 (the default demo port) is never used.

param(
    [int]$Port = 8870,
    [string]$EnvFile = "",
    [switch]$SkipDemo
)

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
$script:failed = 0

function Step([string]$name, [bool]$ok, [string]$detail = "") {
    if ($ok) { Write-Host ("PASS  {0}{1}" -f $name, $(if ($detail) { " - $detail" } else { "" })) }
    else { Write-Host ("FAIL  {0}{1}" -f $name, $(if ($detail) { " - $detail" } else { "" })); $script:failed++ }
}

# 1. python + venv
$ver = & python -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
$verOk = $false
if ($LASTEXITCODE -eq 0 -and $ver) {
    $parts = $ver.Split(".")
    $verOk = ([int]$parts[0] -gt 3) -or ([int]$parts[0] -eq 3 -and [int]$parts[1] -ge 11)
}
Step "python 3.11 or newer on PATH" $verOk ("found $ver" )
if (-not $verOk) { Write-Host "INSTALL CHECK FAIL"; exit 1 }
if (-not (Test-Path $py)) {
    & python -m venv .venv
    Step "create .venv" (Test-Path $py)
} else {
    Step "create .venv" $true "already present"
}

# 2. install
& $py -m pip install -e ".[dev,llm,server,browser,windows,frames]" -q 2>&1 | Out-Null
Step "pip install -e .[dev,llm,server,browser,windows,frames]" ($LASTEXITCODE -eq 0)
& $py -m playwright install chromium 2>&1 | Out-Null
Step "playwright chromium available" ($LASTEXITCODE -eq 0)

# 3. .env
$envPath = Join-Path $root ".env"
if (-not (Test-Path $envPath)) {
    $source = ""
    if ($EnvFile -and (Test-Path $EnvFile)) { $source = $EnvFile }
    elseif (Test-Path (Join-Path (Split-Path -Parent $root) ".env")) { $source = Join-Path (Split-Path -Parent $root) ".env" }
    elseif (Test-Path (Join-Path (Split-Path -Parent (Split-Path -Parent $root)) ".env")) { $source = Join-Path (Split-Path -Parent (Split-Path -Parent $root)) ".env" }
    if ($source) { Copy-Item $source $envPath }
    elseif (Test-Path (Join-Path $root ".env.example")) { Copy-Item (Join-Path $root ".env.example") $envPath; $source = ".env.example (empty values: fill FLEET_TOKEN and FIREWORKS_API_KEY)" }
    Step ".env present" (Test-Path $envPath) ("copied from " + $source)
} else {
    Step ".env present" $true "already there"
}
$hasToken = (Test-Path $envPath) -and ((Get-Content $envPath -Raw) -match "(?m)^FLEET_TOKEN=\S+")
if ($hasToken) { Step ".env has FLEET_TOKEN" $true }
else { Write-Host "SKIP  .env has FLEET_TOKEN (empty .env: demo steps skipped)" }

# 4. offline + marked tests (the README's third command)
& $py -m pytest -q 2>&1 | Tee-Object -Variable testOut | Select-Object -Last 3 | Out-Host
Step "pytest -q" ($LASTEXITCODE -eq 0) (($testOut | Select-Object -Last 1))

if ($SkipDemo -or -not $hasToken) {
    if (-not $SkipDemo) { Write-Host "SKIP  demo steps (no FLEET_TOKEN in .env)" }
} else {
    # 5. demo on a spare port
    $out = & powershell -ExecutionPolicy Bypass -File (Join-Path $root "scripts\demo.ps1") -NoBrowser -Port $Port 2>&1 | Out-String
    Step "demo.ps1 -NoBrowser -Port $Port" ($LASTEXITCODE -eq 0)
    # 6. demo check
    & $py (Join-Path $root "scripts\demo_check.py") --port $Port 2>&1 | Out-Host
    Step "demo_check.py --port $Port" ($LASTEXITCODE -eq 0)
    # 7. stop
    & powershell -ExecutionPolicy Bypass -File (Join-Path $root "scripts\stop.ps1") -Port $Port 2>&1 | Out-Null
    Step "stop.ps1 -Port $Port" ($LASTEXITCODE -eq 0)
}

if ($script:failed -eq 0) { Write-Host "INSTALL CHECK PASS"; exit 0 }
Write-Host ("INSTALL CHECK FAIL ({0} step(s))" -f $script:failed)
exit 1
