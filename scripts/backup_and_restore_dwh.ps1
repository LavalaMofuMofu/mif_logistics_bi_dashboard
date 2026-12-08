<#
.SYNOPSIS
    Backup and Disaster Recovery script for PT. MIF Logistics Data Warehouse.

.DESCRIPTION
    Implements the Backup & Disaster Recovery strategy (RPO <= 24 hours, RTO <= 2 hours):
      - Backup Mode (default):
          1. Logical SQL dump of PostgreSQL 16 (mif_logistics_dwh) via Docker pg_dump
          2. Compressed ZIP archive of Gold Star Schema Parquet tables (data/lake/gold/)
          3. Automatic retention cleanup (removes backups older than -RetentionDays, default 30)
      - Restore Mode (-RestoreSqlFile <path>):
          1. Recreates schema and restores PostgreSQL 16 database from the specified .sql dump
          2. Runs sql/validate_dwh.sql reconciliation checks to verify 100% recovery integrity

.EXAMPLE
    # Run daily backup:
    powershell -ExecutionPolicy Bypass -File scripts\backup_and_restore_dwh.ps1

    # Restore from a specific SQL backup dump:
    powershell -ExecutionPolicy Bypass -File scripts\backup_and_restore_dwh.ps1 -RestoreSqlFile backups\mif_dwh_20261208_044500.sql
#>

param(
    [string]$ContainerName = "mif_logistics_postgres",
    [string]$DbUser = "mif_admin",
    [string]$DbName = "mif_logistics_dwh",
    [int]$RetentionDays = 30,
    [string]$RestoreSqlFile = ""
)

$ErrorActionPreference = "Stop"
$ProjectDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$BackupDir = Join-Path $ProjectDir "backups"
if (-not (Test-Path $BackupDir)) {
    New-Item -ItemType Directory -Path $BackupDir | Out-Null
}

if ($RestoreSqlFile -ne "") {
    if (-not (Test-Path $RestoreSqlFile)) {
        Write-Error "Restore file not found: $RestoreSqlFile"
        exit 1
    }
    Write-Host "[RESTORE] Restoring PostgreSQL 16 database '$DbName' from $RestoreSqlFile ..." -ForegroundColor Cyan
    Get-Content $RestoreSqlFile -Raw | docker exec -i $ContainerName psql -U $DbUser -d $DbName
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "[VALIDATE] Running post-recovery reconciliation (sql/validate_dwh.sql) ..." -ForegroundColor Cyan
    $ValidateSql = Join-Path $ProjectDir "sql\validate_dwh.sql"
    Get-Content $ValidateSql -Raw | docker exec -i $ContainerName psql -U $DbUser -d $DbName
    Write-Host "[OK] Disaster Recovery restore and KPI validation completed." -ForegroundColor Green
    exit 0
}

$Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$SqlOut = Join-Path $BackupDir "mif_dwh_$Timestamp.sql"
$GoldZip = Join-Path $BackupDir "mif_gold_parquet_$Timestamp.zip"

Write-Host "[BACKUP] Dumping PostgreSQL 16 ('$DbName') from container '$ContainerName' ..." -ForegroundColor Cyan
docker exec $ContainerName pg_dump -U $DbUser -d $DbName --clean --if-exists > $SqlOut
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$GoldDir = Join-Path $ProjectDir "data\lake\gold"
if (Test-Path $GoldDir) {
    Write-Host "[BACKUP] Archiving Gold Star Schema Parquet layer -> $GoldZip ..." -ForegroundColor Cyan
    Compress-Archive -Path (Join-Path $GoldDir "*") -DestinationPath $GoldZip -Force
}

Write-Host "[RETENTION] Pruning backup files older than $RetentionDays days ..." -ForegroundColor Cyan
$Cutoff = (Get-Date).AddDays(-$RetentionDays)
Get-ChildItem -Path $BackupDir -File | Where-Object { $_.LastWriteTime -lt $Cutoff } | Remove-Item -Force

Write-Host "[OK] Backup complete:" -ForegroundColor Green
Write-Host "  SQL Dump   : $SqlOut"
Write-Host "  Gold Layer : $GoldZip"
