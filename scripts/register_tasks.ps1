# Registers two Windows scheduled tasks for the current user. Run this on ONE machine only,
# otherwise both machines will do the daily run.
#   StockIntel-PreMarket  : weekdays 08:30  (pre-market note)
#   StockIntel-PostMarket : weekdays 19:00  (exchange files are published in the evening)
# Times are this computer's local time; set the PC to India time or adjust below.
# Remove with: Unregister-ScheduledTask -TaskName StockIntel-PreMarket, StockIntel-PostMarket
$root = Split-Path -Parent $PSScriptRoot
$script = Join-Path $root "scripts\run_daily.ps1"
$days = "Monday", "Tuesday", "Wednesday", "Thursday", "Friday"
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

$pre = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$script`" -Pre"
Register-ScheduledTask -TaskName "StockIntel-PreMarket" -Action $pre -Settings $settings -Force `
    -Trigger (New-ScheduledTaskTrigger -Weekly -DaysOfWeek $days -At "08:30") | Out-Null

$post = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$script`""
Register-ScheduledTask -TaskName "StockIntel-PostMarket" -Action $post -Settings $settings -Force `
    -Trigger (New-ScheduledTaskTrigger -Weekly -DaysOfWeek $days -At "19:00") | Out-Null

Get-ScheduledTask -TaskName "StockIntel-*" | Select-Object TaskName, State
