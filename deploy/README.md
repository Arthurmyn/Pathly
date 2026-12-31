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
| `EMAIL_BACKEND`, `SMTP_*`, `EMAIL_FROM` | Optional: `smtp` and the mail server. By default reminders are only logged |

`POSTGRES_PASSWORD` is used when the database is first created; later it must be changed in PostgreSQL too. `API_DOMAIN` is built into the frontend: rebuild after changing it.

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
docker compose logs --tail 50 backend
```

## Back up and restore
```
docker compose exec -T db sh -c 'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' > pathly-$(date +%F).dump
docker compose exec -T db sh -c 'pg_restore --clean --if-exists -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < pathly-DATE.dump
```
Back up before every update and keep a copy outside the server: the dump contains personal data.

## Roll back
Check out the previous commit, then build and start again. Migrations are not undone by this; restore the backup if the old code cannot work with the new schema. `docker compose down` keeps the data; `down -v` deletes the database.
