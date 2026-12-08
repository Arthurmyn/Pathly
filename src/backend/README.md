# src/backend

FastAPI backend on plain PostgreSQL (psycopg 3, versioned SQL migrations, no ORM, no pgvector).

Current state: the runnable skeleton from DIP-22 (health endpoints, a connection pool, the `universities` table with a repository) plus the catalogue schema from DIP-24 (`sources`, `programmes`, `requirements`, `deadlines`), the applicant schema from DIP-25 (`users`, `applicant_profiles`, `applications`, `eligibility_results`, `roadmaps`, `roadmap_tasks`, `roadmap_task_dependencies`) and from DIP-26 `verification_log` and `knowledge_chunks` with full-text search, with database constraints and tests. The new tables have no repositories or endpoints yet. It is not the MVP.

## Catalogue schema (DIP-24)
| Table | Holds | Rules the database enforces |
|---|---|---|
| `sources` | Where a record comes from: URL, title, tier 1 (official) to 3 | URL is `http(s)` and unique; tier is 1, 2 or 3 |
| `programmes` | A programme of a university: slug, level, field, language, format, official URL | Level is bachelor, master or phd; slug is unique; a university with programmes cannot be deleted |
| `requirements` | Type (`kind`), `operator`, `value` (JSONB), `pathway`, `status`, `verified_at`, `valid_until`, `source_id` | Every requirement has a source and a status; the value fits the operator (`gte`/`lte` a number, `in` a non-empty list, `eq` one value); the value is NULL exactly when the status is Missing; Verified needs `verified_at`; `valid_until` is not before `verified_at`; Conflict needs a note; a language requirement names its test |
| `deadlines` | `kind`, `label`, `operator`, `due_date`, `pathway`, `status`, `verified_at`, `valid_until`, `source_id` | The same source and status rules; the date is NULL exactly when the status is Missing |

Deleting a programme deletes its requirements and deadlines. A source still used by any of them cannot be deleted.
Not enforced by the database yet: only a Tier 1 source can make a record Verified. The application's status rules (`effectiveStatus`) apply it when a record is read.

## Applicant schema (DIP-25)
| Table | Holds | Rules the database enforces |
|---|---|---|
| `users` | E-mail and role | Role is `applicant` or `administrator`; the e-mail is stored in lower case and is unique |
| `applicant_profiles` | One profile per user: degree, field, target level and countries, GPA, language tests and exams (JSONB), work experience, funding, documents | Every answer may be NULL until onboarding finishes; GPA is 0 to 4; enumerated answers take only the values the rules know |
| `applications` | A programme the applicant prepares for | One per user and programme; a programme with applications cannot be deleted |
| `eligibility_results` | Latest outcome of each requirement for an application, with the effective record status and the date of evaluation | Outcome is met, not_met, pending or unknown; a record that is not Verified can only give Unknown; one result per requirement and application |
| `roadmaps` | The current roadmap of an application and the verified deadline its dates count back from | One per application; the deadline is NULL when it is not Verified |
| `roadmap_tasks` | Title, reason, type, offset in days, date, `asap`, `done`, and the requirement that caused the task | A task marked `asap` has a date; the offset is not negative |
| `roadmap_task_dependencies` | Which tasks a task waits for | Both tasks belong to the same roadmap; a task does not wait for itself |

Deleting a user deletes their profile, applications, results and roadmaps. Every foreign key has an index (checked by a test).
Not enforced by the database: that only applicants own applications, and that dependencies have no cycles. The application layer checks these.

## Verification log and knowledge chunks (DIP-26)
| Table | Holds | Rules the database enforces |
|---|---|---|
| `verification_log` | Requirement, administrator, old and new status, optional note, time | Both statuses are one of the five data statuses; a requirement or a user with history cannot be deleted (also blocks deleting its programme) |
| `knowledge_chunks` | Plain-text passage, its source, optionally the programme and one of its requirements, status, generated `search` tsvector | Every chunk has a source; a linked requirement belongs to the linked programme; deleting the requirement clears only the link; a source in use cannot be deleted |

Search uses PostgreSQL full-text search with the `english` configuration and a GIN index on `search` (no embeddings, no pgvector). The query the advisor will use, with ranking:
```sql
SELECT id, body, ts_rank_cd(search, query) AS rank
FROM knowledge_chunks, websearch_to_tsquery('english', $1) AS query
WHERE search @@ query AND status = 'verified'
ORDER BY rank DESC
LIMIT 5;
```
Not enforced by the database: that `admin_id` is a user with the administrator role. The application layer checks it.

## Layout
| Path | Content |
|---|---|
| `app/main.py` | FastAPI app, `GET /health` (liveness) and `GET /health/db` (readiness) |
| `app/config.py` | Settings from environment variables |
| `app/db.py` | Connection pool and the `get_conn` request dependency |
| `app/repositories/` | Plain SQL access that returns typed Pydantic models |
| `db/migrations/` | Versioned `.sql` migrations with `-- migrate:up` and `-- migrate:down` parts |
| `../../tests/backend/` | Automated tests |

## Run with Docker (recommended)
Requires Docker Desktop.
```
cp .env.example .env        # run from the repository root; set a local password in .env
docker compose up --build
```
This starts PostgreSQL, applies the migrations with [dbmate](https://github.com/amacneil/dbmate), then starts the backend.
- API: http://localhost:8000/health and http://localhost:8000/health/db
- OpenAPI documentation: http://localhost:8000/docs

Stop with `docker compose down` (add `-v` to delete the database volume).

## Run on your machine
```
cd src/backend
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
export DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/DBNAME   # a running PostgreSQL
uvicorn app.main:app --reload
```
To create the tables, apply the migrations (`docker compose up migrate` after starting the `db` service, or run `dbmate up` yourself).

## Test
From the repository root, with PostgreSQL running (for example `docker compose up -d db migrate`):
```
pip install -e "src/backend[dev]"
export DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/DBNAME   # or TEST_DATABASE_URL
pytest tests/backend
```
Without a database the health and migration-file tests still run and the database tests are skipped.

The tests create their own temporary schema inside the database, apply every migration to it, roll back everything each test writes, and drop the schema at the end, so they leave no data behind and do not touch your real tables.

## Adding a migration
Create `db/migrations/<timestamp>_<name>.sql` with both parts:
```
-- migrate:up
CREATE TABLE ...;

-- migrate:down
DROP TABLE ...;
```
`test_migrations.py` checks that every file has both parts and that all migrations apply and roll back on an empty database.
