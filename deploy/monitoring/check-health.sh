#!/usr/bin/env bash
# Uptime check (DIP-78): one line per address, exit 1 if any fails.
#   deploy/monitoring/check-health.sh https://API_DOMAIN https://SITE_DOMAIN
# An address that ends in nothing is checked at /health and /health/db (the API); give
# CHECK_PATHS="/" for the website. Use it from cron or from another machine.
set -u
paths="${CHECK_PATHS:-/health /health/db}"
failed=0
for base in "$@"; do
  for path in $paths; do
    url="${base%/}$path"
    out="$(curl -sS -o /dev/null --max-time "${TIMEOUT:-10}" -w '%{http_code} %{time_total}' "$url" 2>&1)"
    code="${out%% *}"
    if [ "$code" = "200" ]; then
      printf '%s OK   %s %ss\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$url" "${out#* }"
    else
      printf '%s FAIL %s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$url" "$out" >&2
      failed=1
    fi
  done
done
[ "$#" -gt 0 ] || { echo "usage: check-health.sh URL..." >&2; exit 2; }
exit "$failed"
