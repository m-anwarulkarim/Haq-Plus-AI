#!/usr/bin/env bash
# Daily database backup (gzip'd pg_dump), keeps the newest 14 files.
# Install:  (crontab -l; echo "17 3 * * * /opt/haqplus/deploy/backup.sh >> /opt/haqplus/backups/backup.log 2>&1") | crontab -
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; . ./.env; set +a

mkdir -p backups
stamp="$(date +%Y%m%d-%H%M%S)"
file="backups/haqplus-${stamp}.sql.gz"
docker compose -f docker-compose.prod.yml --env-file .env exec -T db \
  pg_dump -U "${POSTGRES_USER}" "${POSTGRES_DB}" | gzip > "$file"
chmod 600 "$file"
ls -1t backups/haqplus-*.sql.gz | tail -n +15 | xargs -r rm -f
echo "$(date -Is) wrote $file ($(du -h "$file" | cut -f1))"
