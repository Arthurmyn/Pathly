#!/usr/bin/env bash
# Keeps the application logs (DIP-78): the last 24 hours of every service, compressed, one file per
# day, for LOG_KEEP_DAYS (default 30). Docker itself keeps only 5 files of 10 MB per service.
# The logs hold no request bodies, tokens or personal data (DIP-51); still keep them on the server.
#   deploy/monitoring/save-logs.sh            LOG_DIR (default /var/log/pathly)
set -euo pipefail
DEPLOY="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_DIR="${LOG_DIR:-/var/log/pathly}"
umask 077
mkdir -p "$LOG_DIR"
file="$LOG_DIR/pathly-$(date -u +%F).log.gz"
(cd "$DEPLOY" && docker compose logs --no-color --timestamps --since 24h) | gzip > "$file.partial"
mv "$file.partial" "$file"
find "$LOG_DIR" -maxdepth 1 -name 'pathly-*.log.gz' -mtime "+${LOG_KEEP_DAYS:-30}" -delete
echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) saved $file ($(wc -c < "$file" | tr -d ' ') bytes)"
