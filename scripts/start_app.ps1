# Starts the interactive app (if it is not already running), rebuilds the HTML dashboard and opens both.
# Run:  powershell -ExecutionPolicy Bypass -File scripts\start_app.ps1
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:PYTHONPATH = "src"

& .\.venv\Scripts\python.exe -m stockintel dashboard

$running = $false
try { $running = (Invoke-WebRequest 'http://localhost:8501/_stcore/health' -UseBasicParsing -TimeoutSec 3).StatusCode -eq 200 } catch {}
if (-not $running) {
    Start-Process -FilePath "$root\.venv\Scripts\python.exe" -WorkingDirectory $root -WindowStyle Minimized `
        -ArgumentList '-m', 'streamlit', 'run', 'app\app.py', '--server.headless=true', '--server.port=8501', '--browser.gatherUsageStats=false'
    foreach ($i in 1..30) {
        Start-Sleep -Seconds 2
        try { if ((Invoke-WebRequest 'http://localhost:8501/_stcore/health' -UseBasicParsing -TimeoutSec 3).StatusCode -eq 200) { $running = $true; break } } catch {}
    }
}
if (Test-Path "$root\dashboard\dashboard.html") { Start-Process "$root\dashboard\dashboard.html" }
if (-not $running) {
    Write-Host 'The app did not start. Run: .venv\Scripts\streamlit run app\app.py'
    exit 1
}
Start-Process 'http://localhost:8501'
Write-Host "App: http://localhost:8501 (stop it with 'Stop Application.bat'). Dashboard: $root\dashboard\dashboard.html"
