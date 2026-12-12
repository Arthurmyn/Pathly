#!/bin/sh
# Container entry point. Render sets PORT; locally it is 8000.
# With RUN_MIGRATIONS=1 the pending migrations are applied first, and the app does not start if
# they fail. Docker Compose leaves it unset: its own migrate service does this step.
set -eu

if [ "${RUN_MIGRATIONS:-0}" = "1" ]; then
    # MIGRATION_DATABASE_URL: a direct (not pooled) connection for the migrations; defaults
    # to DATABASE_URL.
    # dbmate's driver does not know channel_binding, which Neon puts in its connection strings
    # (libpq, used by the app, does); drop it for the migrations only.
    MIGRATE_URL=$(python -c '
import sys, urllib.parse as u
p = u.urlsplit(sys.argv[1])
q = [(k, v) for k, v in u.parse_qsl(p.query) if k != "channel_binding"]
print(u.urlunsplit(p._replace(query=u.urlencode(q))))
' "${MIGRATION_DATABASE_URL:-$DATABASE_URL}")
    DATABASE_URL="$MIGRATE_URL" dbmate --migrations-dir ./db/migrations --no-dump-schema --wait up
fi

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
