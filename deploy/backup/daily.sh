#!/usr/bin/env bash
# The loop of the `backup` service (deploy/docker-compose.yml): a backup every day at 02:00 UTC,
# and one at start when the newest is older than 20 hours. A failed backup is logged and retried
# the next day; the container keeps running so that the next one is not missed.
. "$(dirname "${BASH_SOURCE[0]}")/common.sh"
while true; do
  newest="$(ls -1t "$BACKUP_DIR"/pathly-*.dump 2>/dev/null | head -n 1 || true)"
  if [ -z "$newest" ] || [ -n "$(find "$newest" -mmin +1200 2>/dev/null)" ]; then
    "$HERE/backup.sh" || log "ERROR backup failed"
  fi
  now="$(date -u +%s)"
  next="$(date -u -d 'today 02:00' +%s)"
  [ "$next" -gt "$now" ] || next="$(date -u -d 'tomorrow 02:00' +%s)"
  log "next backup in $(( (next - now) / 60 )) minutes"
  sleep "$(( next - now ))"
  "$HERE/backup.sh" || log "ERROR backup failed"
done
