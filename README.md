# Pathly: a digital platform to support admission to higher education programmes

[![CI](https://github.com/Arthurmyn/Pathly/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Arthurmyn/Pathly/actions/workflows/ci.yml?query=branch%3Amain)

Diploma project, Astana IT University (AITU), Software Engineering. Working title of the project: *Development of a Digital Platform to Support Admission to Higher Education Programs*.

Pathly turns an applicant's profile and goals into a verified, explainable and actionable admission pathway. Every requirement and deadline carries its source and an absolute verification date, eligibility is computed by deterministic rules, and the AI advisor (planned) answers only from verified records. Pathly does not submit applications: the applicant submits on the official website of the university or scholarship.

Demo: <https://stepup.website> (shows only what is in the database: the pilot dataset of programmes and universities; requirement values appear once they are confirmed from official sources)

## Problem statement
Applicants to Bachelor's, Master's and Doctoral programmes in Kazakhstan and abroad collect requirements from many sources: university websites, the national testing organisation, scholarship portals such as Bolashak, language test providers and informal channels. Requirements differ by country, university, degree and admission pathway, and they change over time. Applicants cannot easily check whether they meet a requirement, what they are missing, what to do next and by when, and it is often unclear whether a piece of information is still valid or has been verified.

## Target users
- **Applicants** to Bachelor's, Master's and Doctoral/PhD programmes in Kazakhstan and abroad (primary users).
- **Administrators**: the project team, who keep requirement data verified.
- Teachers, mentors and supervisors are a future extension and not part of this project.

## Expected outcomes
- **D1** A functional MVP: applicant profile and AI-assisted onboarding, programme information with verified requirements, eligibility matching and gap analysis, personalised roadmap, source-grounded AI advisor and an administrator workflow for verification.
- **D2** A pilot dataset of 20 verified programmes across the three degree levels, with official sources and verification dates.
- **D3** Technical documentation: requirements, architecture, diagrams and technology selection.
- **D4** An evaluation report on the effectiveness of the platform.

## Team
| Member | Responsibilities |
|---|---|
| Artur Jaxygaliyev | Backend, database, API, main frontend (layout, dashboard, catalogue, eligibility results, roadmap, administrator panel), repository and project management |
| Dinara Medeubek | AI and machine learning (onboarding, extraction, source-grounded answering), data, business analysis, evaluation and documentation |

Supervisor: Altynbek Seitenov. The allocation follows section 10.2 of the proposal. Contributions are traced through commits, pull requests, reviews and YouTrack tasks.

## Scope and current status
**In scope (MVP)**: applicant profiles and AI-assisted onboarding (Must); programme and university information with verified requirements (Must); eligibility matching and gap analysis (Must); personalised roadmaps (Must); source-grounded AI advisor and administrator verification workflow (Must); application checklist, deadline tracking and email reminders (Should).
**Out of scope**: payments, live classes, community features, a mobile app, automatic scraping of university websites, document upload, and mentor, teacher and supervisor dashboards (future extension). The platform does not replace official application systems.

**Status on 1 January 2027:**
- Done: applicant sign-up, log-in and roles; the applicant profile and the AI-assisted onboarding; the catalogue of the 20 pilot programmes with sources and verification dates; eligibility matching and gap analysis; roadmaps, shortlist, checklist and reminders; the source-grounded advisor with citations and refusals; the administrator verification workflow; end-to-end, security, performance and fault-injection tests; a production deployment with backups and health checks ([deploy/README.md](deploy/README.md)); documentation and diagrams.
- Open: the planned usability sessions with measured times, the manual accessibility checks and the other known limitations in [docs/defects.md](docs/defects.md); confirmation of the technology decisions by the supervisor.
- Limits: the data is the pilot dataset only; the AI advisor and AI onboarding need a language model key (see [Setup](#setup-run-and-test)), without it the applicant fills in the profile by hand and the advisor is unavailable.

## Pilot dataset

The 20 pilot programmes, their sources and gaps are described in [docs/dataset.md](docs/dataset.md). To load them into a clean database: [Setup, step 3](#3-load-the-pilot-data).

Security review (roles, tokens, input validation, secrets, dependencies) with its results and open points: [docs/security-checklist.md](docs/security-checklist.md). Run the secret scan with `python3 scripts/secret_scan.py`.

## Selected technologies
| Layer | Choice |
|---|---|
| Frontend | Next.js (App Router), React, TypeScript, Tailwind CSS; unit tests with Vitest |
| Backend | Python, FastAPI, REST/JSON |
| Database | PostgreSQL 16 through psycopg 3 (no ORM), versioned SQL migrations applied by dbmate |
| AI layer (planned) | Retrieval of Verified records by SQL with full-text search, an LLM API behind a provider-neutral interface |
| Tooling | Docker Compose, pytest, ESLint, GitHub, YouTrack, Vercel (demo hosting) |

## Links
- YouTrack: [project DIP](https://udp.youtrack.cloud/dashboard?id=177-0) and [Scrum board](https://udp.youtrack.cloud/agiles/204-5/current)
- Documentation index: [docs/README.md](docs/README.md)
  - [Project proposal](docs/proposal.md), [evidence log](docs/evidence.md), [literature review](docs/literature_review.md), [comparison with existing systems](docs/existing_system_comparison.md)
  - [Technology comparison](docs/technology-comparison.md), [ADR-0001: technology stack](docs/decisions/ADR-0001-tech-stack.md), [ADR-0002: eligibility engine](docs/decisions/ADR-0002-eligibility-engine.md), [ADR-0003: grounded AI advisor](docs/decisions/ADR-0003-grounded-ai-advisor.md), [ADR-0004: authentication and RBAC](docs/decisions/ADR-0004-authentication-and-rbac.md), [architecture description](docs/architecture.md)
  - Diagrams: [diagrams/](diagrams/) (Mermaid sources) and [docs/img/](docs/img/) (SVG and PNG exports)
  - [Evaluation plan](docs/evaluation.md), [evaluation protocol](evaluation/README.md), [project management and risks](docs/project_management.md)
  - Working rules: see [Contributing](#contributing) below

## Repository structure
| Path | Content |
|---|---|
| `src/frontend/` | Source code: Next.js application ([README](src/frontend/README.md)) |
| `src/backend/` | Source code: FastAPI application, SQL migrations ([README](src/backend/README.md)) |
| `src/ai/` | Source code: AI layer (not started) |
| `docs/` | Documentation ([index](docs/README.md)): proposal, evidence, literature review, comparisons, ADR, architecture description; images in `docs/img/` |
| `diagrams/` | Editable Mermaid sources; readable exports in `docs/img/` (command to regenerate them in [diagrams/README.md](diagrams/README.md)) |
| `tests/` | Automated tests: `backend/` (pytest) and `frontend/` (Vitest) ([README](tests/README.md)) |
| `evaluation/` | Evaluation protocol and, later, datasets |
| `config/` | Configuration templates |
| `.env.example` | Configuration example with placeholder values |
| `docker-compose.yml` | Local PostgreSQL, migrations and backend |
| `deploy/` | Production stack for one server ([deploy/README.md](deploy/README.md)) |
| `.github/` | CI workflow, pull request template and code owners |

Dependency definitions: `src/backend/pyproject.toml` and `src/frontend/package.json` (with `package-lock.json`).

## Setup, run and test
Checked on 1 January 2027 on a clean clone of `main` (macOS, Docker Desktop, Node.js 24, Python 3.14): every command below was run in this order. Commands start in the repository root unless a `cd` says otherwise.

### Requirements
- Git, Docker Desktop (or Docker Engine with Compose 2.24 or newer), Node.js 22.12 or newer and npm.
- Python 3.9 or newer, only to run the backend tests outside Docker. Use a virtual environment: on current macOS (Homebrew) and Linux `pip install` outside one is refused (PEP 668).
- Free ports 5432 (PostgreSQL), 8000 (API) and 3000 (website). If one is taken, for example by PostgreSQL installed on your computer, set `POSTGRES_PORT` or `BACKEND_PORT` in `.env` (step 1) and use the same port in `DATABASE_URL` below.

### 1. Clone and configure
```
git clone https://github.com/Arthurmyn/Pathly.git
cd Pathly
cp .env.example .env
```
Edit `.env` (it is not committed):
- `POSTGRES_PASSWORD` and the password inside `DATABASE_URL`: any local password, the same in both.
- `JWT_SECRET`: a random string of at least 32 characters. The backend refuses to start with the placeholder `change-me`. Make one with `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`.
- Optional, for the AI advisor and the AI onboarding: `LLM_PROVIDER=anthropic` and `ANTHROPIC_API_KEY=...`. Without them both answer "not configured" (503) and the profile form still works.

### 2. Start the database, migrations and backend
```
docker compose up --build -d
docker compose ps -a                   # db healthy, backend up, migrate exited (0)
curl http://localhost:8000/health/db   # {"status":"ok","database":"up"}
```
The `migrate` service applies every SQL migration before the backend starts. The OpenAPI documentation is at <http://localhost:8000/docs>. Logs: `docker compose logs backend`. Stop with `docker compose down` (the data stays; `down -v` deletes it).

### 3. Load the pilot data
```
docker compose --profile seed run --rm seed
docker compose exec backend python -m app.jobs.knowledge     # the passages the advisor answers from
curl "http://localhost:8000/programs?limit=1"                # "total": 20
```
The seed loads 20 universities, 20 programmes, 126 requirements and 20 deadlines ([docs/dataset.md](docs/dataset.md)). Running it again is safe. The `jobs` container repeats the knowledge step every day.

### 4. Open the frontend
```
cd src/frontend
npm ci
npm run dev            # http://localhost:3000
```
`/programs` lists the 20 programmes from the API. Create an account at `/register` and log in at `/login`. The website calls the API at `http://localhost:8000`; to use another address set `NEXT_PUBLIC_API_URL` before `npm run dev` or `npm run build`. Production build: `npm run build && npm start`.

To try the administrator area, make your account an administrator (from the repository root):
```
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB" -c "UPDATE users SET role = '"'"'administrator'"'"' WHERE email = '"'"'you@example.com'"'"'"'
```
then log in again.

### 5. Run the tests and checks
```
# frontend: unit tests, lint, type check, production build
cd src/frontend
npm test && npm run lint && npm run typecheck && npm run build
cd ../..

# backend: in a virtual environment, against the database of step 2
python3 -m venv .venv && source .venv/bin/activate
pip install -e "src/backend[dev]"
export DATABASE_URL=postgresql://pathly:your-password@localhost:5432/pathly   # the values of .env
pytest tests/backend tests/scripts
ruff check --config src/backend/pyproject.toml src/backend tests src/frontend/scripts scripts
(cd src/backend && mypy app)
```
The tests create their own temporary schema and roll back what they write, so the seeded data is not touched. Without a database the health and migration-file tests still run and the database tests are skipped. The backup tests need PostgreSQL client tools (`pg_dump`, version 16 or newer) and are skipped without them. The end-to-end and accessibility tests are separate: [tests/README.md](tests/README.md).

GitHub Actions runs these checks, except the production build, on every pull request and on `main` ([ci.yml](.github/workflows/ci.yml)): the jobs `Backend` (with a PostgreSQL 16 service) and `Frontend`. More options for the backend, such as running without Docker: [src/backend/README.md](src/backend/README.md).

## Contributing
- Branches: `DIP-<n>-short-description`, for example `DIP-12-er-diagram`. Commits: `DIP-<n>: Imperative summary`.
- Every change goes through a pull request that names the YouTrack task; the pull request template lists what to fill in.
- At least one review by the other team member is required before merge. No direct pushes to `main`, no force pushes, no history rewriting.
- The `Backend` and `Frontend` checks must be green before merge.
- Each member commits from their own GitHub account. Tags such as `prob-period-1` are never moved or deleted.
- No secrets, real applicant data or real documents in the repository; use `.env.example` for placeholders.
- Language: English; Russian translations, if any, go under `docs/ru/`.

## License
No licence has been chosen yet. Until one is added, all rights are reserved by the authors.
