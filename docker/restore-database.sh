#!/usr/bin/env bash
# Destructive to the selected application's data. Run only during an approved restore.
set -euo pipefail
: "${AGE_IDENTITY:?Set the backup decryption identity path}"
: "${CONFIRM_RESTORE:?Set CONFIRM_RESTORE=restore-production-database to confirm}"
test "$CONFIRM_RESTORE" = restore-production-database || { printf 'Confirmation did not match\n' >&2; exit 1; }
test "$#" -eq 1 || { printf 'Usage: bash docker/restore-database.sh backup.sql.age\n' >&2; exit 1; }
test -f "$1"
age -d -i "$AGE_IDENTITY" "$1" | docker compose --env-file .env.production -f compose.prod.yaml exec -T db sh -c 'export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; exec mysql --user=root "$MYSQL_DATABASE"'
