#!/usr/bin/env bash
# One backup of the Pathly database (DIP-78): a compressed pg_dump, checked, with the row counts
# of every table beside it so that a restore can be compared with what was saved.
#   deploy/backup/backup.sh            BACKUP_DIR (default /var/backups/pathly), KEEP_DAYS (default 14)
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/common.sh"

umask 077
mkdir -p "$BACKUP_DIR"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
file="$BACKUP_DIR/pathly-$stamp.dump"

log "backup start $file"
table_counts "$POSTGRES_DB" > "$file.counts.partial"
pg pg_dump -Fc -d "$POSTGRES_DB" > "$file.partial"

# A dump that cannot be read back is not a backup.
entries="$(pg pg_restore --list < "$file.partial" | grep -c . || true)"
[ "$entries" -gt 10 ] || { rm -f "$file.partial" "$file.counts.partial"; die "the dump looks empty ($entries entries)"; }

mv "$file.counts.partial" "$file.counts"
mv "$file.partial" "$file"
bytes="$(wc -c < "$file" | tr -d ' ')"
log "backup ok file=$file bytes=$bytes tables=$(wc -l < "$file.counts" | tr -d ' ')"

# Rotation: what is older than KEEP_DAYS goes. Copies on another machine are up to the operator.
find "$BACKUP_DIR" -maxdepth 1 -name 'pathly-*.dump*' -mtime "+$KEEP_DAYS" -print -delete |
  while read -r old; do log "removed old backup $old"; done
