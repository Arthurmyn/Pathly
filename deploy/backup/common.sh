# Shared by the backup scripts (DIP-78). Sourced, not run.
#
# Where the PostgreSQL tools run:
#   default          inside the `db` container of this Compose project: `docker compose exec -T db`
#   PG_EXEC=""       directly, with the usual PGHOST, PGPORT and PGPASSWORD variables
# POSTGRES_USER and POSTGRES_DB come from the environment or from deploy/.env.

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEPLOY="$(cd "$HERE/.." && pwd)"

if [ -f "$DEPLOY/.env" ]; then
  for name in POSTGRES_USER POSTGRES_DB; do
    if [ -z "${!name:-}" ]; then
      value="$(grep -E "^$name=" "$DEPLOY/.env" | tail -n 1 | cut -d= -f2-)"
      [ -n "$value" ] && export "$name=$value"
    fi
  done
fi
: "${POSTGRES_USER:?Set POSTGRES_USER (environment or deploy/.env)}"
: "${POSTGRES_DB:?Set POSTGRES_DB (environment or deploy/.env)}"

BACKUP_DIR="${BACKUP_DIR:-/var/backups/pathly}"
KEEP_DAYS="${KEEP_DAYS:-14}"

RUN=()
if [ -n "${PG_EXEC-docker compose exec -T db}" ]; then
  read -r -a RUN <<< "${PG_EXEC-docker compose exec -T db}"
fi

# pg TOOL ARGS...: one PostgreSQL tool, as the database user.
pg() {
  local tool="$1"; shift
  if [ ${#RUN[@]} -gt 0 ]; then
    (cd "$DEPLOY" && "${RUN[@]}" "$tool" -U "$POSTGRES_USER" "$@")
  else
    "${PG_BIN:+$PG_BIN/}$tool" -U "$POSTGRES_USER" "$@"
  fi
}

log() { printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }
die() { log "ERROR $*" >&2; exit 1; }

# table_counts DATABASE: "table|rows" for every table in the public schema, sorted.
table_counts() {
  local query
  query="$(pg psql -At -d "$1" -c "
    SELECT string_agg(format('SELECT %L AS t, count(*) AS n FROM %I.%I', table_name, table_schema, table_name),
                      ' UNION ALL ' ORDER BY table_name)
    FROM information_schema.tables
    WHERE table_schema = 'public' AND table_type = 'BASE TABLE'")"
  [ -n "$query" ] || die "no tables in $1"
  pg psql -At -F'|' -d "$1" -c "SELECT t, n FROM ($query) c ORDER BY t"
}
