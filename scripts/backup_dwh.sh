#!/usr/bin/env bash
# ==============================================================================
# PT. MIF Logistics — PostgreSQL 16 & Gold Parquet Backup / Restore Script
# Target SLA: RPO <= 24 hours | RTO <= 2 hours | Retention: 30 days
# ==============================================================================
set -euo pipefail

CONTAINER_NAME="${CONTAINER_NAME:-mif_logistics_postgres}"
DB_USER="${DB_USER:-mif_admin}"
DB_NAME="${DB_NAME:-mif_logistics_dwh}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
BACKUP_DIR="$PROJECT_DIR/backups"
mkdir -p "$BACKUP_DIR"

if [[ "${1:-}" == "--restore" && -n "${2:-}" ]]; then
    RESTORE_FILE="$2"
    echo "[RESTORE] Restoring $DB_NAME from $RESTORE_FILE ..."
    docker exec -i "$CONTAINER_NAME" psql -U "$DB_USER" -d "$DB_NAME" < "$RESTORE_FILE"
    echo "[VALIDATE] Running sql/validate_dwh.sql ..."
    docker exec -i "$CONTAINER_NAME" psql -U "$DB_USER" -d "$DB_NAME" < "$PROJECT_DIR/sql/validate_dwh.sql"
    echo "[OK] Restore & validation completed."
    exit 0
fi

TS="$(date +%Y%m%d_%H%M%S)"
SQL_OUT="$BACKUP_DIR/mif_dwh_${TS}.sql"
GOLD_TAR="$BACKUP_DIR/mif_gold_parquet_${TS}.tar.gz"

echo "[BACKUP] Dumping PostgreSQL 16 ($DB_NAME) -> $SQL_OUT ..."
docker exec "$CONTAINER_NAME" pg_dump -U "$DB_USER" -d "$DB_NAME" --clean --if-exists > "$SQL_OUT"

if [[ -d "$PROJECT_DIR/data/lake/gold" ]]; then
    echo "[BACKUP] Archiving Gold Parquet layer -> $GOLD_TAR ..."
    tar -czf "$GOLD_TAR" -C "$PROJECT_DIR/data/lake" gold
fi

echo "[RETENTION] Removing backups older than $RETENTION_DAYS days ..."
find "$BACKUP_DIR" -type f -mtime +"$RETENTION_DAYS" -delete

echo "[OK] Backup complete: $SQL_OUT & $GOLD_TAR"
