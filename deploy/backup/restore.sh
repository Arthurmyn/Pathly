#!/usr/bin/env bash
# Puts a backup back into the LIVE database (DIP-78). Replaces what is there. Stop the backend and
# the jobs first (`docker compose stop backend jobs`) and run restore-test.sh on the same dump.
#   deploy/backup/restore.sh DUMP --yes
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/common.sh"

dump="${1:-}"; [ -f "$dump" ] || die "usage: restore.sh DUMP --yes"
[ "${2:-}" = "--yes" ] || die "this replaces the data of $POSTGRES_DB; add --yes to go on"
log "restore start dump=$dump into=$POSTGRES_DB"
pg pg_restore --clean --if-exists --no-owner --exit-on-error -d "$POSTGRES_DB" < "$dump"
if [ -f "$dump.counts" ]; then
  table_counts "$POSTGRES_DB" | diff -u "$dump.counts" - || die "the restored tables differ from the backup"
fi
log "restore ok"
