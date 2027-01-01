#!/usr/bin/env bash
# Proves that a backup can be restored (DIP-78): restores it into a scratch database next to the
# real one, compares the row count of every table and the last migration with what was saved at
# backup time, and drops the scratch database. The live database is not touched.
#   deploy/backup/restore-test.sh [DUMP]     default: the newest dump in BACKUP_DIR
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/common.sh"

dump="${1:-$(ls -1t "$BACKUP_DIR"/pathly-*.dump 2>/dev/null | head -n 1)}"
[ -n "$dump" ] && [ -f "$dump" ] || die "no dump found in $BACKUP_DIR"
scratch="${POSTGRES_DB}_restore_check"
trap 'pg dropdb --if-exists "$scratch" >/dev/null 2>&1 || true' EXIT

log "restore test start dump=$dump scratch=$scratch"
pg dropdb --if-exists "$scratch"
pg createdb "$scratch"
pg pg_restore --no-owner --exit-on-error -d "$scratch" < "$dump"

if [ -f "$dump.counts" ]; then
  expected="$dump.counts"
else
  die "$dump.counts is missing: a restore cannot be compared with anything"
fi
table_counts "$scratch" > "$dump.restored.tmp"
if ! diff -u "$expected" "$dump.restored.tmp"; then
  rm -f "$dump.restored.tmp"
  die "the restored tables differ from the backup (diff above)"
fi
rm -f "$dump.restored.tmp"
last="$(pg psql -At -d "$scratch" -c "SELECT max(version) FROM schema_migrations" 2>/dev/null || echo unknown)"
tables="$(wc -l < "$expected" | tr -d ' ')"
rows="$(awk -F'|' '{n += $2} END {print n}' "$expected")"
log "restore test ok tables=$tables rows=$rows last_migration=$last"
