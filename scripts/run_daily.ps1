# Post-market run: prices, indices, scan, workbook, report, sync. Safe to run more than once a day.
# Usage: powershell -ExecutionPolicy Bypass -File scripts\run_daily.ps1 [-Pre]
param([switch]$Pre)
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:PYTHONPATH = "src"
$log = Join-Path $root "output\logs"
New-Item -ItemType Directory -Force $log | Out-Null
$stamp = Get-Date -Format "yyyy-MM-dd_HHmm"
if ($Pre) {
    & "$root\.venv\Scripts\python.exe" -m stockintel daily-report --pre *> (Join-Path $log "$stamp`_pre-market.log")
} else {
    & "$root\.venv\Scripts\python.exe" -m stockintel daily-report *> (Join-Path $log "$stamp`_post-market.log")
}
