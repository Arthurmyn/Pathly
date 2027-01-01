#!/usr/bin/env bash
# Exit 1 when the newest backup is missing or older than MAX_AGE_HOURS (default 26).
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/common.sh"
newest="$(ls -1t "$BACKUP_DIR"/pathly-*.dump 2>/dev/null | head -n 1 || true)"
[ -n "$newest" ] || die "no backup in $BACKUP_DIR"
max="${MAX_AGE_HOURS:-26}"
[ -z "$(find "$newest" -mmin "+$(( max * 60 ))")" ] || die "the newest backup is older than $max hours: $newest"
log "backup ok newest=$newest (not older than $max hours)"
