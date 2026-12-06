# Stops the interactive app listening on port 8501.
# Only Python processes are stopped, so another program that happens to use the port is left alone.
$port = 8501
$ids = @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty OwningProcess -Unique)
if (-not $ids) {
    Write-Host "The app is not running (nothing is listening on port $port)."
    exit 0
}
$stopped = 0
foreach ($id in $ids) {
    $proc = Get-Process -Id $id -ErrorAction SilentlyContinue
    if (-not $proc) { continue }
    if ($proc.ProcessName -notlike 'python*' -and $proc.ProcessName -notlike 'streamlit*') {
        Write-Host "Port $port is used by '$($proc.ProcessName)', which is not this app. Left running."
        Write-Host "If you started the app with Docker, stop it with: docker compose down"
        continue
    }
    try {
        Stop-Process -Id $id -Force -ErrorAction Stop
        $stopped++
    } catch {
        Write-Host "Could not stop process $id : $($_.Exception.Message)"
    }
}
if ($stopped) { Write-Host "App stopped." }
