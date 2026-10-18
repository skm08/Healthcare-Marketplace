#!/usr/bin/env bash
# Requires Docker Compose and age. Output is encrypted before touching disk.
set -euo pipefail
umask 077
: "${AGE_RECIPIENT:?Set the off-host backup encryption recipient}"
backup_dir="${BACKUP_DIR:-./backups}"
mkdir -p "$backup_dir"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
compose=(docker compose --env-file .env.production -f compose.prod.yaml)
"${compose[@]}" exec -T db sh -c 'export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; exec mysqldump --user=root --single-transaction --quick --routines --triggers --events --no-tablespaces --set-gtid-purged=OFF "$MYSQL_DATABASE"' | age -r "$AGE_RECIPIENT" -o "$backup_dir/database-$stamp.sql.age"
"${compose[@]}" exec -T backend tar -C /app/media -cf - . | age -r "$AGE_RECIPIENT" -o "$backup_dir/media-$stamp.tar.age"
printf 'Encrypted database and media backups created in %s for %s. Copy off-host and verify restoration.\n' "$backup_dir" "$stamp"
