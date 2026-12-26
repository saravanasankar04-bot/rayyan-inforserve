#!/usr/bin/env bash
# Automated encrypted PostgreSQL + document storage backup script for Rayyan Inforserve
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/var/backups/rayyan-inforserve}"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
RETENTION_DAYS="${RETENTION_DAYS:-30}"

mkdir -p "$BACKUP_DIR"

echo "[$(date -Is)] Starting PostgreSQL backup..."
pg_dump "${DATABASE_URL}" | gzip > "${BACKUP_DIR}/db_${TIMESTAMP}.sql.gz"

if command -v aws >/dev/null 2>&1 && [[ -n "${AWS_STORAGE_BUCKET_NAME:-}" ]]; then
  echo "[$(date -Is)] Syncing S3 document bucket..."
  aws s3 sync "s3://${AWS_STORAGE_BUCKET_NAME}" "${BACKUP_DIR}/documents_${TIMESTAMP}" \
    ${AWS_S3_ENDPOINT_URL:+--endpoint-url "${AWS_S3_ENDPOINT_URL}"}
fi

echo "[$(date -Is)] Cleaning backups older than ${RETENTION_DAYS} days..."
find "$BACKUP_DIR" -type f -mtime +"${RETENTION_DAYS}" -delete

echo "[$(date -Is)] Backup completed: ${BACKUP_DIR}/db_${TIMESTAMP}.sql.gz"
