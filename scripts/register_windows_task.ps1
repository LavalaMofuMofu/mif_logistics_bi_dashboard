<#
.SYNOPSIS
    Register Windows Task Scheduler jobs for PT. MIF Logistics daily ETL pipeline
    and automated PostgreSQL 16 Data Warehouse backup.

.DESCRIPTION
    Creates two scheduled tasks aligned with BAB II Subbab 2.8:
      1. MIF_Logistics_Daily_ETL    -> Runs daily at 02:00 WIB (etl/run_etl.py --notify-success)
      2. MIF_Logistics_Daily_Backup -> Runs daily at 04:45 WIB (scripts/backup_and_restore_dwh.ps1)

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\register_windows_task.ps1
#>

param(
    [string]$PythonExe = "python",
    [switch]$Unregister
)

$ProjectDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$EtlTaskName = "MIF_Logistics_Daily_ETL"
$BackupTaskName = "MIF_Logistics_Daily_Backup"

if ($Unregister) {
    Unregister-ScheduledTask -TaskName $EtlTaskName -Confirm:$false -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $BackupTaskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "[INFO] Scheduled tasks removed." -ForegroundColor Yellow
    exit 0
}

$EtlAction = New-ScheduledTaskAction `
    -Execute $PythonExe `
    -Argument "etl\run_etl.py --notify-success" `
    -WorkingDirectory $ProjectDir
$EtlTrigger = New-ScheduledTaskTrigger -Daily -At 2:00AM

Register-ScheduledTask `
    -TaskName $EtlTaskName `
    -Action $EtlAction `
    -Trigger $EtlTrigger `
    -Description "Daily 02:00 WIB Medallion ETL & PostgreSQL 16 load for PT. MIF Logistics (with 3x Retry & SMTP alert)." `
    -Force | Out-Null

$BackupAction = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument "-ExecutionPolicy Bypass -File `"$ProjectDir\scripts\backup_and_restore_dwh.ps1`"" `
    -WorkingDirectory $ProjectDir
$BackupTrigger = New-ScheduledTaskTrigger -Daily -At 4:45AM

Register-ScheduledTask `
    -TaskName $BackupTaskName `
    -Action $BackupAction `
    -Trigger $BackupTrigger `
    -Description "Daily 04:45 WIB PostgreSQL 16 pg_dump & Gold Parquet snapshot backup for PT. MIF Logistics." `
    -Force | Out-Null

Write-Host "[OK] Registered Windows Scheduled Tasks:" -ForegroundColor Green
Write-Host "  - $EtlTaskName (Daily 02:00 WIB)"
Write-Host "  - $BackupTaskName (Daily 04:45 WIB)"
