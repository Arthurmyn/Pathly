# Production deployment

Everything runs on one server with Docker Compose: Caddy (HTTPS), the frontend, the backend, PostgreSQL 16 and the daily jobs. Only Caddy publishes ports (80 and 443).

| Address | Service |
|---|---|
| `https://SITE_DOMAIN` | Frontend (Next.js) |
| `https://API_DOMAIN` | Backend (FastAPI) |

## Before the first start
- A Linux server with Docker Engine and Compose 2.24 or newer; the firewall allows 22, 80 and 443.
- DNS `A` records of both names point to the server. Caddy cannot get certificates without them.

## Settings
Create `deploy/.env` on the server, `chmod 600` it and never commit it.

| Variable | Value |
|---|---|
| `SITE_DOMAIN`, `API_DOMAIN` | The two host names, without `https://` |
| `POSTGRES_USER`, `POSTGRES_DB` | `pathly` |
| `POSTGRES_PASSWORD` | `openssl rand -hex 32`; letters and digits only, it is part of a URL |
| `JWT_SECRET` | `openssl rand -hex 48`; changing it signs everybody out |
| `WWW_DOMAIN` | Optional: redirects to `SITE_DOMAIN`; set it only when its DNS record points here |
| `EXTRA_ORIGINS` | Optional: more origins that may call the API, with a leading comma: `,https://example.org` |
| `LLM_PROVIDER`, `ANTHROPIC_API_KEY` | Optional: `anthropic` and the key. Without them the AI advisor and onboarding are unavailable. Leave `LLM_PROVIDER` out rather than empty |
| `LLM_MODEL`, `LLM_REFUSAL_FALLBACK` | Optional: `claude-haiku-5-5` and `false` by default. Claude Haiku 5.5 has no server-side fallback for refused requests; set the second to `true` only for a model that has one |
| `EMAIL_BACKEND`, `SMTP_*`, `EMAIL_FROM` | Optional: `smtp` and the mail server. By default reminders are only logged |

`POSTGRES_PASSWORD` is used when the database is first created; later it must be changed in PostgreSQL too. `API_DOMAIN` is built into the frontend: rebuild after changing it.

## On a server that already has a Caddy
Two programs cannot hold ports 80 and 443 of one address. If another project's Caddy has them, Pathly runs without its own:
1. `docker network create pathly_edge`, once.
2. Add to `deploy/.env`: `COMPOSE_FILE=docker-compose.yml:docker-compose.shared.yml`. The commands below stay the same.
3. In the other project's compose file, attach only its Caddy to the external network `pathly_edge` (keep its `default` network), and add the site blocks of [Caddyfile](Caddyfile) to its Caddyfile with the real names and the targets `pathly-frontend:3000` and `pathly-backend:8000`. Copy the blocks whole, with their security headers, and copy them again when [Caddyfile](Caddyfile) changes. Check with `docker compose exec caddy caddy validate --config /etc/caddy/Caddyfile`, then apply with `docker compose exec caddy caddy reload --config /etc/caddy/Caddyfile`; the path depends on that project's compose file.

The projects share nothing else: Pathly has its own containers, networks, volumes and secrets. If the other project deploys its own copy of those two files, make the same change in its repository.

To keep the build off the server, build on another computer and load the images, then start with `up -d --no-build`:
```
docker build --platform linux/amd64 -t pathly-backend src/backend
docker build --platform linux/amd64 -t pathly-frontend --build-arg NEXT_PUBLIC_API_URL=https://API_DOMAIN src/frontend
docker save pathly-backend pathly-frontend | gzip | ssh USER@SERVER 'gunzip | docker load'
```

## Start and update
From `deploy/`:
```
git pull
docker compose build
docker compose up -d          # applies new migrations first
docker compose ps
```
Load the pilot dataset once, after the first start:
```
docker compose --profile seed run --rm seed
docker compose exec backend python -m app.jobs.knowledge
```
Make a registered account an administrator:
```
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"'
UPDATE users SET role = 'administrator' WHERE email = '...';
```

## Check
```
curl https://API_DOMAIN/health/db     # {"status":"ok","database":"up"}
curl -I https://API_DOMAIN/docs       # 200: the API documentation (Swagger UI); ReDoc is at /redoc
docker compose logs --tail 50 backend
```

## Back up and restore (DIP-78)
**Schedule.** The `backup` service starts with everything else and makes a compressed `pg_dump` every day at 02:00 UTC (and one at start if the newest is older than 20 hours). Files go to `deploy/backups/` (change with `BACKUP_HOST_DIR`): `pathly-DATE.dump` and `pathly-DATE.dump.counts` (the row count of every table at that moment). A dump that cannot be read back is deleted, not kept. Files older than 14 days (`BACKUP_KEEP_DAYS`) are removed. The folder is in `.gitignore`: a dump holds personal data.

**Copy off the server.** A backup on the same disk does not survive the disk. Add a line to the server's crontab, for example `30 2 * * * rsync -a --chmod=F600 /path/to/deploy/backups/ USER@OTHER:pathly-backups/`.

**By hand**, from `deploy/` on the server (the scripts run `pg_dump` inside the `db` container):
```
BACKUP_DIR=$PWD/backups backup/backup.sh            # one backup now, before every update
BACKUP_DIR=$PWD/backups backup/check-backup.sh      # exit 1 if the newest is older than 26 hours
BACKUP_DIR=$PWD/backups backup/restore-test.sh      # restore the newest into a scratch database and compare
```
`restore-test.sh` restores into `POSTGRES_DB_restore_check`, compares the row count of every table with the `.counts` file and prints `restore test ok` or the difference, then drops the scratch database. The live data is not touched. Run it after the first backup and then about once a month; a backup that was never restored is not known to work. Proof that it works: [docs/backup-restore-demo.md](../docs/backup-restore-demo.md).

**Restore for real** (the live database is replaced):
```
docker compose stop backend jobs
BACKUP_DIR=$PWD/backups backup/restore-test.sh backups/pathly-DATE.dump     # is this dump good?
BACKUP_DIR=$PWD/backups backup/restore.sh backups/pathly-DATE.dump --yes
docker compose start backend jobs
```
What was written after the backup is lost: at most one day.

## Monitoring and logs (DIP-78)
**Health endpoints.** `GET /health` says the application runs; `GET /health/db` also runs a query and answers 503 when the database is down. The backend container has a Docker health check on `/health/db` (every 15 s, restarted by `restart: unless-stopped` only when the process exits; look at `docker compose ps`).

**Uptime checks from outside.** `.github/workflows/uptime.yml` calls `API_URL/health`, `API_URL/health/db` and `SITE_URL/` every 10 minutes from GitHub. A failing run e-mails the people who watch the repository's Actions. One-time setup: *Settings > Secrets and variables > Actions > Variables*, add `SITE_URL` and `API_URL` (`https://...`, no trailing slash); until then the run fails with that message. The same check runs anywhere: `deploy/monitoring/check-health.sh https://API_DOMAIN` (and `CHECK_PATHS=/ ... https://SITE_DOMAIN`); it prints one line per address and exits 1 on any failure, so it fits cron (`*/5 * * * * ... || mail -s "Pathly down" ADDRESS`). GitHub may start a scheduled run a few minutes late.

**Application logs.** The backend writes one JSON line per event to stderr: requests (method, route template, status, duration, `request_id`), jobs and errors with the exception class, never request bodies, tokens or personal data ([DIP-51](../src/backend/README.md)). Docker keeps the last 5 files of 10 MB per service (`docker compose logs --tail 100 backend`). To keep more, run `deploy/monitoring/save-logs.sh` daily from cron (`15 2 * * * /path/deploy/monitoring/save-logs.sh`): it saves the last 24 hours of every service to `LOG_DIR` (default `/var/log/pathly`) as `pathly-DATE.log.gz` and removes files older than 30 days (`LOG_KEEP_DAYS`). Find one failed request by its id: `zcat /var/log/pathly/pathly-DATE.log.gz | grep REQUEST_ID`; the id is in the `X-Request-ID` header and in the error body.

What to look at when an alert arrives: `docker compose ps` (unhealthy or restarting), `docker compose logs --tail 100 backend db`, `df -h` (a full disk stops both PostgreSQL and the backups), then the last backup with `backup/check-backup.sh`.

## Roll back
Check out the previous commit, then build and start again. Migrations are not undone by this; restore the backup if the old code cannot work with the new schema. `docker compose down` keeps the data; `down -v` deletes the database.
