# src/backend

FastAPI backend on plain PostgreSQL (psycopg 3, versioned SQL migrations, no ORM, no pgvector).

Current state: registration, login and JWT authentication from DIP-27, the runnable skeleton from DIP-22 (health endpoints, a connection pool, the `universities` table with a repository) plus the catalogue schema from DIP-24 (`sources`, `programmes`, `requirements`, `deadlines`), the applicant schema from DIP-25 (`users`, `applicant_profiles`, `applications`, `eligibility_results`, `roadmaps`, `roadmap_tasks`, `roadmap_task_dependencies`) and from DIP-26 `verification_log` and `knowledge_chunks` with full-text search, with database constraints and tests. Except for `users`, the new tables have no repositories or endpoints yet. It is not the MVP.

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
| `applications` | A programme the applicant prepares for, its `status` and when the status last changed (DIP-42) | One per user and programme; a programme with applications cannot be deleted; the status is one of the seven below |
| `application_checklist_ticks` | Checklist items the applicant has ticked, by key, and when (DIP-42) | One tick per item and application; the key is `req-<id>` or `doc-<key>`; deleted with the application |
| `eligibility_results` | Latest outcome of each requirement for an application, with the effective record status and the date of evaluation | Outcome is met, not_met, pending or unknown; a record that is not Verified can only give Unknown; one result per requirement and application |
| `roadmaps` | Every version of an application's roadmap and the verified deadline its dates count back from | Versions are numbered per application; exactly one is current (DIP-41); the deadline is NULL when it is not Verified |
| `roadmap_tasks` | Title, reason, type, offset in days, date, `asap`, `done`, the requirement that caused the task, a stable `key` and `kept` (DIP-41) | A task marked `asap` has a date; the offset is not negative; `key` is unique in a roadmap; a kept task is done |
| `roadmap_task_dependencies` | Which tasks a task waits for | Both tasks belong to the same roadmap; a task does not wait for itself |

Deleting a user deletes their profile, applications, checklist ticks, results and roadmaps. Every foreign key has an index (checked by a test).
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

## Knowledge chunk builder and verified-only retrieval (DIP-47)
`app/services/knowledge.py` (rules in `app/domain/knowledge.py`, pure Python; migration `20261217000200_extend_knowledge_chunks.sql`).

- **Builder.** `sync(conn, today, programme_id=None)` makes one chunk per Verified requirement or deadline: one sentence such as `MSc Data Science (Example University). Standard entry: IELTS at least 6.5, no section below 6.`, with the record's `source_id`, `verified_at` and last valid day (`valid_until`, or the default window of `app/domain/freshness.py`). Chunks of a record that is Stale, Unverified, Missing, in Conflict, expired or deleted are deleted; running it twice changes nothing. The job `python -m app.jobs.knowledge [--today] [--programme]` runs it daily (the `jobs` service in `docker-compose.yml`). Built chunks have `built = true` and a link to exactly one record (`requirement_id` or `deadline_id`, one chunk per record).
- **Retrieval.** `search(conn, query, today, programme_id=None, limit=5)` runs the full-text query (`websearch_to_tsquery('english', ...)`, `ts_rank_cd`, GIN index) over built chunks with `status = 'verified'` and `valid_until >= today`, then checks every candidate against the LIVE record on `today`: the record must be Verified (`effective_status`, so a Tier 1 source) and inside its validity window, the chunk's source must be the record's, and the chunk text must equal what the record says now. So a Stale, Unverified, Missing or Conflict record is never returned, even before the next `sync`, and a record whose value changed is withheld until its chunk is rebuilt. Each result (`Passage`) carries the text, kind, record id, programme, the source (url, title, tier), `verified_at` and `valid_until`.
- Hand-made chunks (no linked record) cannot be checked, so `search` never returns them. The query is a web-style search: all words must match, `or` widens it.
- Not done: an API endpoint, embeddings, and any use by the advisor (it will call `search`). Tests: `tests/backend/test_knowledge_builder.py` (rules, builder, every non-verified status, the validity boundary, forged chunks, the schema).

## Seed script (DIP-56)
`python -m app.jobs.seed` loads the pilot dataset (universities, sources, page snapshots, programmes, requirements, deadlines) from `src/frontend/lib/data/catalogue.json` and `docs/snapshots/` into a migrated database, in one transaction, and can be run again. In Docker: `docker compose --profile seed run --rm seed`. What it loads and what it cannot is in [docs/dataset.md](../../docs/dataset.md). Tests: `tests/backend/test_seed.py`.

## Authentication (DIP-27)
| Endpoint | Does | Result |
|---|---|---|
| `POST /auth/register` `{email, password}` | Creates an applicant account (the role is never taken from the request) and signs it in | 201 with a token; 409 if the e-mail exists; 422 for an invalid e-mail or a password outside 8 to 128 characters |
| `POST /auth/login` `{email, password}` | Checks the password | 200 with a token; 401 `Incorrect e-mail or password` for an unknown e-mail or a wrong password (the same answer, and the same hashing work) |
| `GET /auth/me` | Returns the account of the bearer token | 200; 401 for a missing, malformed, expired or wrongly signed token or a deleted account |
| `DELETE /auth/me` `{password}` | Deletes the applicant's account and all of its data (DIP-52, see below) | 204; 403 for a wrong password or an administrator; 401 without a valid token; 422 without a password; 429 after 10 attempts a minute |

Both POST endpoints answer `{access_token, token_type: "bearer", expires_in, user}`. Send the token as `Authorization: Bearer <token>`. Protected endpoints use the `get_current_user` dependency from `app/routers/auth.py`.
- Passwords: scrypt (N=2^15, r=8, p=3) with a random 16-byte salt per password, stored in `users.password_hash` as `scrypt$N$r$p$salt$hash`. The plain password is never stored, returned or logged: request models use `SecretStr`, and the 422 handler removes the submitted values from its answer.
- Tokens: HS256 JWT with `sub` (user id), `role`, `iat` and `exp`; lifetime `ACCESS_TOKEN_MINUTES` (default 30). Only HS256 is accepted, so `alg: none` tokens are refused.
- Secret: `JWT_SECRET` comes from the environment (`.env`, never committed). The backend does not start with a value shorter than 32 characters or one that starts with `change-me`. Generate one with `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`.

The frontend uses these endpoints through a client typed from the OpenAPI schema (DIP-58). After changing an endpoint, run `python -m app.jobs.export_openapi` (writes `src/frontend/lib/api/openapi.json`) and then `npm run api:types` in `src/frontend`; `tests/backend/test_export_openapi.py` fails until the file matches the API.

## Roles and endpoint guards (DIP-28)
Two roles: `applicant` and `administrator` (`users.role`). Every protected route depends on `require_roles(...)` from `app/routers/auth.py`:
| Route | Allowed roles | Without a token | Wrong role |
|---|---|---|---|
| `GET /auth/me` | applicant, administrator | 401 | not possible |
| `GET /admin/users` | administrator | 401 | 403 |

Public routes: `/health`, `/health/db`, `POST /auth/register`, `POST /auth/login`.
- The role is read from the database on every request, not from the token, so a changed role applies at once and a token cannot claim a role it does not have. Registration always creates an applicant; there is no endpoint that makes an administrator yet (insert one in SQL).
- To protect a new route: put `Depends(require_roles("administrator"))` (or `require_any_role`) on the route or on its router, as `app/routers/admin.py` does.
- `tests/backend/test_access_control.py` lists every route of the app and fails if one is neither public nor guarded, then calls each protected route with no token, a bad token and each role. A new router must be added to its `ROUTERS` list.
- `tests/backend/test_api_endpoints.py` (DIP-70) is the integration suite for the whole API. One table holds, for each of the 58 endpoints, at least one positive case (allowed role, valid input, the documented status) and one negative case (invalid input, unknown id, conflict, wrong role or a database that is down); every guarded endpoint also gets a generated check that no token is 401 and every role that is not allowed is 403. Requests go through the real app and a real PostgreSQL schema; only the language model is a fake. `test_every_endpoint_has_a_positive_and_a_negative_case` fails when a route is added without cases. CI (`.github/workflows/ci.yml`, job Backend) runs it with the rest of `tests/backend` against a PostgreSQL 16 service (`TEST_DATABASE_URL`).

- Not built yet: refresh tokens, logout and revocation, password reset, e-mail confirmation, rate limiting of login attempts, an endpoint to create administrators.

## Domain models and status rules (DIP-29)
`app/domain/records.py` holds `Requirement`, `Deadline` and `Source` as immutable dataclasses with no database or framework code. They mirror `effectiveStatus` in `src/frontend/lib/status.ts` and the table constraints.
| Method | Rule |
|---|---|
| `effective_status(today)` | The stored status, except that a Verified record without a Tier 1 source is Unverified, and one past its `valid_until` is Stale |
| `is_usable(today)` | True only when the effective status is Verified. `valid_until` is the last valid day: usable the day before and on it, not the day after. No `valid_until` means no expiry |
| `expire(today)` | A Verified record past `valid_until` comes back as a copy with status Stale; any other record is returned unchanged |

The constructors refuse what the database refuses: unknown status, kind or operator, a blank label or pathway, a value (or date) that is empty when the status is not Missing and present when it is, a Verified record without `verified_at`, `valid_until` before `verified_at`, a Conflict without a note, a language requirement without its test. `tests/backend/test_domain_records.py` covers every status and the validity boundary for both classes. Nothing loads these classes from the database yet.

## Verification service (DIP-30)
The allowed status changes are in `app/domain/verification.py` (`ALLOWED_TRANSITIONS`, `check_transition`) and drawn in [diagrams/record-status.mmd](../../diagrams/record-status.mmd):

| From | Allowed to |
|---|---|
| Missing | Unverified |
| Unverified | Verified, Conflict, Missing |
| Verified | Verified (re-verification), Stale, Conflict, Unverified |
| Stale | Verified, Unverified, Conflict, Missing |
| Conflict | Verified, Unverified, Missing |

Every other change is refused with `TransitionError`. Also refused: Verified when the source is not Tier 1, any status except Missing without a value, Conflict without a note.

`VerificationService(conn).change_status(requirement_id, target, admin_id, note=None, value=..., valid_until=None, today=None)` in `app/services/verification.py`, in one transaction:
1. checks that `admin_id` is an administrator (`NotAdministrator` otherwise);
2. locks the requirement row (`SELECT ... FOR UPDATE`), so concurrent changes run one after the other;
3. checks the transition against the stored status and the tier of the requirement's source;
4. updates the requirement: Verified sets `verified_at` to today and `valid_until` to the given date or today plus 180 days; Unverified and Missing clear the dates; Missing clears the value; Conflict stores the note;
5. writes one `verification_log` row with the administrator, old and new status, note and time.

A refused change writes nothing. The administrator API (DIP-33, below) is the HTTP front of this service. `tests/backend/test_verification_rules.py` covers all 25 status pairs in the rules; `tests/backend/test_verification_service.py` covers all 25 through the service on PostgreSQL, plus the Tier 1, value, note, date, role and logging rules.

## Administrator API: queues and status changes (DIP-33)
All routes are administrator-only (401 without a token, 403 for an applicant; see `app/routers/admin.py`).
| Route | Does |
|---|---|
| `GET /admin/queue?status=stale&status=conflict&limit=100&offset=0` | Records that cannot be used as facts today, in queue order: conflict, stale, missing, unverified. `status` is optional and may repeat (`stale`, `missing`, `unverified`, `conflict`; anything else is 422). The answer has `counts` per queue (ignoring the filter), `total` and `items` |
| `PATCH /admin/requirements/{id}/status` `{status, note?, value?, valid_until?}` | Moves one requirement to a new status with `VerificationService` (the administrator is the account in the token). Answers with the log entry (`log_id`, `from_status`, `to_status`, `at`, ...) and the new `verified_at` and `valid_until` |
| `GET /admin/requirements/{id}/log` | Every logged change of the requirement, oldest first, with the administrator's e-mail |

- A queue item shows the status **on the day of the request**: a Verified record past `valid_until`, or one without a Tier 1 source, is already in the Stale or Unverified queue before the daily job runs (`status` is the effective status, `stored_status` what is stored). The rule is `Requirement.effective_status` from `app/domain/records.py`, not a second copy in SQL.
- `PATCH` answers 404 for an unknown requirement and 409 for a refused change (a transition that is not allowed, no Tier 1 source, no value, a Conflict without a note, a past validity date, a value or date sent for the wrong status); nothing is written then. The 409 message says why. Every accepted change writes exactly one `verification_log` row in the same transaction.
- `value` is only for Unverified (leaving Missing needs it); leave it out to keep the stored value. `valid_until` is only for Verified; the default is 180 days from today.
- Not built: deadlines (the log has no place for them yet), editing anything but the status, a global audit-log route. `tests/backend/test_admin_queue.py` covers the queues, the filters, the whole life cycle through the API, every refusal and the roles.

## Administrator API: catalogue data (DIP-34)
With these routes a complete programme is entered without database access. All are administrator-only, answer 404 for an unknown id, 409 for a duplicate or a record others depend on, and 422 for invalid input or a reference to a record that does not exist (nothing is written on an error). Request bodies refuse unknown fields, and the limits repeat the database constraints.
| Resource | Routes |
|---|---|
| Universities | `GET/POST /admin/universities`, `GET/PATCH/DELETE /admin/universities/{id}` |
| Sources | `GET/POST /admin/sources`, `GET/PATCH/DELETE /admin/sources/{id}` |
| Programmes | `GET/POST /admin/programmes` (`?university_id=`), `GET/PATCH/DELETE /admin/programmes/{id}`; the GET of one returns its requirements and deadlines |
| Requirements | `POST /admin/programmes/{id}/requirements`, `GET/PATCH/DELETE /admin/requirements/{id}` |
| Deadlines | `POST /admin/programmes/{id}/deadlines`, `GET/PATCH/DELETE /admin/deadlines/{id}` |

Order of entry: university, source, programme, then its requirements and deadlines (each names a source). Then verify the requirements with `PATCH /admin/requirements/{id}/status` (DIP-33).
- **Status.** A new requirement or deadline is Unverified when it has a value (a date) and Missing when it has none; it is never created Verified, because that needs a Tier 1 source and an archived snapshot. `status` cannot be sent.
- **Editing what a record says** (a requirement's value, operator, kind, test, section minimum or source; a deadline's date, operator, kind or source) takes away its verification: the record becomes Unverified (Missing if the value is removed) and its dates, snapshot, conflict note and changed-source flag are cleared. The move must be an allowed transition, so a Verified record cannot lose its value directly (409: change the status first). For a requirement the move is written to `verification_log` with a note that names the edited fields; deadlines have no log yet. Editing only the label, pathway or unit changes no status, and writing the same value again is not an edit.
- **Requirement values:** `gte`/`lte` take a non-negative number (a GPA threshold is 0 to 4), `in` a non-empty list of strings or numbers, `eq` one string, number or boolean; a language requirement names its test (`ielts` or `toefl`) and only IELTS has `section_min` (0 to 9, one decimal). A PATCH is validated as a whole with the stored fields.
- **Sources:** the title can always change; the URL and the tier only while no requirement, deadline, snapshot or passage uses the source (409 otherwise: add a new source).
- **Delete:** a university with programmes, a source in use, a programme with applications or whose requirements have verification history, and a requirement with verification history cannot be deleted (409). Deleting a programme deletes its requirements and deadlines.
- Not built: verifying deadlines, uploading snapshots (`SourceArchive` is used by the daily job and tests), public read routes, bulk import. `tests/backend/test_admin_catalogue.py` enters a complete programme and covers validation, duplicates, references, the status rules on edit, delete rules and roles.

## Programme catalogue API (DIP-35)
Public routes (no account), used by the public pages. The OpenAPI schema (`/docs`, `/openapi.json`) is the contract.
| Route | Does |
|---|---|
| `GET /programs?level=&country=&field=&limit=&offset=` | Programmes that match every filter that is given, ordered by university, name, level. `level` is `bachelor`, `master` or `phd` (anything else is 422); `country` is the university's country and `field` the field of study, both ignoring case and surrounding spaces. Each parameter can repeat and its values are alternatives (`country=Kazakhstan&country=United Kingdom` gives both countries); different parameters are combined with AND. The answer has `total` (before paging), `limit`, `offset` and `items` (programme, its university, `requirements_total`, `requirements_verified`) |
| `GET /programs/{programme_id}` | The programme with all its requirements and deadlines. Each record has `status`, `verified_at`, `valid_until` and its `source` (`url`, `title`, `tier`); 404 for an unknown id |

- `status` is the status **today**, from the same domain rules as the administrator queue (`Requirement.effective_status`): a Verified record past `valid_until` shows Stale, one without a Tier 1 source shows Unverified. `requirements_verified` counts the records that are usable today. `valid_until` is the last valid day.
- Every record is returned whatever its status, so a reader sees what is not verified; a Missing record has `value: null`. The caller decides what to show as fact.
- Not built: text search, a route that lists the filter options, filters by format, language or university, and lookup by slug (the demo frontend routes by slug; it is not connected yet). `tests/backend/test_programme_catalogue.py` uses a seven-programme dataset in three countries and checks each filter, their combinations, paging, the status on the validity boundary and that every response validates against its OpenAPI schema (`jsonschema`, a dev dependency). There is no verified pilot dataset in the repository yet (proposal D2: 20 programmes).

## Matching engine core (DIP-37)
`app/domain/matching/` is a pure Python package (no FastAPI, no database, no clock; a test reads its imports to keep it so). `evaluate(profile, requirement, today)` returns a `Match` (`outcome`, `status`, `explanation`, and the `operator`, `required`, `actual` and `normalisation` it used). The steps follow section 2.10.1 of the proposal as the task names them (the full text is not in the repository):
1. **Status check**: a record that is not Verified today (Stale, Missing, Conflict, Unverified, or Verified without a Tier 1 source) is Unknown with the reason; the profile is not read.
2. **Profile value check**: a value missing from the profile is Unknown and says what to enter.
3. **Normalisation** (`normalise.py`): a GPA on another scale is converted to 4.0 (linear, `gpa / scale * 4`, rounded half up to two decimals; a GPA outside its scale is Unknown); IELTS and TOEFL iBT are alternatives through a concordance table (IELTS 6.5 is TOEFL 79 to 93, and so on from 5.0 to 9.0). Either test can satisfy the requirement; a TOEFL score against an IELTS requirement is exact, an IELTS band against a TOEFL requirement is Unknown when the required score falls inside the band's range; a section minimum cannot be checked from TOEFL. Work outside a related field counts as zero years. A result that rests on a conversion names it in `normalisation` and in the explanation.
4. **Operator evaluation** (`operators.py`, `apply`): `gte` at least, `lte` at most, `eq` equals (text ignores case), `in` one of, `exists` is present, `before` strictly before a date. On a collection (the exams of a profile) `eq` means contains and `in` contains any. Values that cannot be compared raise `OperatorError`, which the engine turns into Unknown instead of a crash.
5. **Explanation**: a sentence with the numbers used, for example `Your GPA 3.6 (converted from 4.5 on a 5-point scale, linear conversion to 4.0) is at least 3.5.`

Outcomes are `met`, `not_met`, `pending` (a planned test or exam) and `unknown`. `exists` and `before` are engine operators only: the `requirements` table stores `gte`, `lte`, `eq` and `in`, and no profile field holds a date yet.
This engine is **not wired into the API yet**. The profile API (DIP-36) still uses `app/domain/eligibility.py`, which deliberately never converts a GPA scale or a language test; switching is a separate decision because the outcomes change (see the PR notes). The concordance table is the commonly published one and has not been checked against an official source. Tests: `tests/backend/test_matching_operators.py` (every operator, conversions, table) and `tests/backend/test_matching_engine.py` (each step and kind, boundaries, purity).

### Matching engine tests (DIP-38)
`tests/backend/test_matching_catalogue.py` holds the test catalogue T1 to T15 (described in [docs/evaluation.md](../../docs/evaluation.md), section 9.5), boundary tests and property tests. The main property: no record that is not Verified on the day (Unverified, Stale, Missing, Conflict, or stored as Verified with a Tier 2 or Tier 3 source, without a source, or past its validity date) gives Met, for any kind, operator, stored value or profile. It is checked on a full grid and on 3,000 seeded random profiles, without a property-testing library. The engine tests need no database. Line coverage of the engine, with a 90% gate:
```
cd src/backend
pytest ../../tests/backend/test_matching_catalogue.py ../../tests/backend/test_matching_engine.py \
  ../../tests/backend/test_matching_operators.py --cov=app.domain.matching --cov-report=term-missing --cov-fail-under=90
```

## Eligibility report (DIP-39)
`GET /applications/{application_id}/eligibility[?pathway=]` is for the applicant who owns the application (403 for an administrator, 401 without a token, 404 for an unknown id or another applicant's application). It runs the matching engine (`app/domain/matching/`) now, on the stored profile and the programme's records as they are today, and answers with `results` and a `summary` (`app/services/eligibility_report.py`, schemas in `app/schemas/eligibility.py`).
- Every **result** has: `outcome` (`met`, `not_met`, `pending` for a planned test or exam, `unknown`), `rule` (what the requirement asks, in words), `applicant_value` (what the profile says, or `Not in your profile yet.`), `source` (url, title, tier), `verification` (`status` today, `verified_at`, `valid_until` and a `text` that is always present, also for a record that was never verified), plus `explanation`, `gap_reason`, and the `required` and `compared_value` (after a GPA or test conversion, with `normalisation`). A test checks all four items on every result for every status.
- **Unknown is never merged into Met.** A requirement whose record is not Verified today (Stale, Unverified, Missing, Conflict, or Verified past `valid_until`) is `unknown` whatever the profile says; a value missing from the profile is `unknown`. The summary counts `met`, `not_met`, `pending` and `unknown` separately and they add up to `total`; `all_met` is true only when there is at least one requirement and all are met.
- **Gaps** (everything that is not Met) are grouped by `gap_reason`, in this order: `requirement_not_met`, `planned_not_taken`, `profile_value_missing`, `cannot_compare` (the profile has a value that cannot be compared, for example a TOEFL score for a section minimum), `record_conflict`, `record_stale`, `record_unverified`, `record_missing`. Each group has a title, what to do, the counts per outcome and its requirements. The reason is derived from the outcome, the record's status today and whether the profile holds the value (`app/domain/matching/summary.py`).
- The summary counts all pathways of the programme together; `?pathway=` restricts the report to one.
- The report is computed on request and writes nothing. It does not read `eligibility_results`, which `PUT /profile` still fills with the older rules of `app/domain/eligibility.py` (they do not convert a GPA scale or a language test), so for a profile on another GPA scale the stored copy can differ from the report. There is no endpoint yet that creates an application.
- Tests: `tests/backend/test_eligibility_endpoint.py` (every status and kind, boundaries, grouping, access, the OpenAPI schema) and `tests/backend/test_eligibility_summary.py` (rule, value and verification texts, reasons, summary).

## Roadmap generator (DIP-40)
`app/domain/roadmap.py` is pure Python (no database, no web framework, no clock). `generate(gaps, deadlines, today)` takes one `GapInput` per requirement (`GapInput.of(requirement_id, requirement, match, profile_has_value)` builds it from a matching result) and the programme's deadlines by kind, and returns a `Roadmap` of ordered `Task`s.
- **Tasks from gaps.** Met gives no task. Not met gives the tasks that close the gap: register, take and send a language test; register for and take an exam; ask admissions about a GPA or a degree; gain work experience. Pending skips the registration. Unknown gives one `verify` task: "Verify with the university" when the record is not Verified, "Confirm and add to your profile" or "Confirm the details of your result" when the record is Verified.
- **Standard documents.** Passport, transcript, recommendation letters, CV, motivation letter and translations are always added, followed by a check of the whole package that waits for all of them. A "documents ready" gap points to that check. The submission task waits for every task on the application deadline.
- **Dates.** A task is dated its deadline minus `offset_days`. Document tasks count back from the `documents` deadline if there is one, and every other task from the `application` deadline. A date that has already passed becomes today (`asap`). If the deadline is not Verified on the day (Unverified, Stale, Missing, Conflict, a Tier 2 or 3 source, expired), is not stored, or has passed, no date is invented: `due_date` is `None`, `date_status` is `to_verify`, and a "Verify the ... deadline" task comes first.
- **Order.** Topological sort. Among the tasks that are ready, the earlier due date goes first, then the larger offset, then the key. A cycle raises `CycleError` naming the tasks in it. A dependency on a task that is not in the plan, or a duplicate key, raises `RoadmapError`.
- **Check.** `check_plan(tasks, deadline_dates)` raises `DeadlineViolation`, listing every problem, when a task is dated after its own deadline or before a task it waits for. A task on the deadline day is accepted, and dates still to be verified are not checked. `generate` runs this check on its own result.

Saving and the endpoints are in the next section. Tests: `tests/backend/test_roadmap_generator.py` covers tasks per gap, dates, ordering, cycles, deadline violations, and 500 seeded random plans.

## E-mail reminders (DIP-43)
`python -m app.jobs.reminders` runs once a day, after the freshness job (the `jobs` service in `docker-compose.yml` runs both). Options: `--today YYYY-MM-DD`, `--offsets 14,7,1`, `--dry-run` (report only, send and record nothing). Settings (environment): `REMINDER_OFFSETS_DAYS` (default `7,3,1`, days before the date), `EMAIL_BACKEND` (`console` by default, which only logs a line; `smtp` needs `SMTP_HOST`, and uses `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `EMAIL_FROM`).

- **Rules** (`app/domain/reminders.py`, pure Python). The N-day reminder is due on the day N days before the date. A run that missed some days still sends it, late, until the date has passed, and of several reached intervals only the most urgent one, so a late start never sends three e-mails at once. A reminder already sent for the same item, date and interval is not sent again; when a date moves, the reminders for the new date start over.
- **What is reminded.** Deadlines of the programme whose record is Verified today (a record past its last valid day is Stale, so it is not reminded) with operator `lte` or `eq`; tasks of the current roadmap that are not done and have a date, when the roadmap's deadline is Verified today. Unverified, stale, conflicting and missing dates give no reminder, and a task whose date is "to verify" has no date. Only applications that are `shortlisted` or `preparing`, for applicant accounts.
- **One e-mail per application per run**, listing everything due, with the date, the verification date and the source of a deadline.
- **The mail service** is an interface (`app/services/email.py`: `EmailSender.send(Email)`, raising `EmailError`). The job depends only on it; tests pass a stub (`tests/backend/stub_email.py`). A failed send records nothing, so the next run tries again; the exit code is 1 when a send failed.
- **Storage.** Table `reminders` (migration `20261216000100_create_reminders.sql`), unique per application, item, date and interval. It is written in the same transaction as the send.
- Limits: a task is checked against the deadline its roadmap was dated from (`roadmaps.deadline_id`), not against a separate documents deadline; the roadmap itself is not recomputed by the job. A crash between the send and the commit can send a reminder twice. Tests: `tests/backend/test_reminder_rules.py` and `tests/backend/test_reminder_job.py`.

## Onboarding profile extraction (DIP-45)
Applicants only. Code: `app/domain/onboarding.py` (pure rules), `app/services/onboarding.py`, `app/routers/onboarding.py`, `app/schemas/onboarding.py`; migration `20261217000100_create_onboarding_drafts.sql`.

| Route | Does |
|---|---|
| `GET /onboarding/draft` | The open draft, or the starting point (`status` `not_started`: the saved profile and the first questions) |
| `POST /onboarding/extract` `{"text"}` | Reads profile values from the applicant's words (up to 4000 characters) into the draft |
| `POST /onboarding/draft/confirm` `{"confirmed": true, "profile"?}` | Saves the proposal, or the applicant's corrected `profile`, as the profile; 422 while required fields are missing |
| `DELETE /onboarding/draft` | Discards the draft (204) |

- **Privacy.** Before the text goes into the prompt, e-mail addresses, the account's own e-mail and its local part, phone numbers (`+` and 9 or more digits), other runs of 9 or more digits (identity numbers), document numbers (1–3 letters and 6 or more digits) and names the applicant introduces (`my name is`, `call me`, `I'm` / `I am` followed by a capitalised word, `меня зовут`, `менің атым`) are replaced by `[email]`, `[phone]`, `[id]`, `[name]`. The prompt holds no user id, draft id or account data. Neither the text nor the model's answer is stored. Limit: a name written without an introduction is not recognised.
- **Schema and validation.** A fixed system prompt asks for one JSON object with the fields of `PUT /profile`; the applicant's text is marked as data, not instructions. Each returned field (each item, for lists) is checked with the same validation as `PUT /profile`. A value out of range, of the wrong kind or for an unknown key is listed in `rejected` with the reason and never enters the proposal. An answer that is not a JSON object is a 502 (`invalid_output`).
- **Merging.** New values replace old ones; countries are added; a language test or an exam replaces the entry with the same name. A new draft starts from the saved profile.
- **Follow-up questions.** Required: `current_degree`, `target_level`, `field`, `target_countries`, `gpa` (with its scale), `language_tests` (a score or a plan), `intake`. `questions` asks fixed questions for the first three that are missing; the model does not write them.
- **Confirmation is the only way to matching.** The draft is in `onboarding_drafts`, which only the onboarding modules use (a test checks this). Eligibility, the report and roadmaps read `applicant_profiles`, written by `PUT /profile` and by the confirmation, which share `app/services/profiles.py` (save and recompute in one transaction).
- **Calls.** Every model call is a row in `onboarding_extractions`: provider, model, version, served model, outcome, duration, accepted and rejected field names; no text. 20 calls per applicant per hour (failed ones count; a discarded draft does not reset it), then 429. The model being unavailable or unconfigured is a 503; refused, failed otherwise or unreadable is a 502, with `{"code", "message", "retryable"}`.
- Tests: `tests/backend/test_onboarding_rules.py`, `tests/backend/test_onboarding_api.py`.

## LLM client (DIP-44)
`app/llm/` is the one way the backend calls a language model. Code builds an `LLMRequest` (messages, optional system prompt, optional `max_tokens`, and a `purpose` such as `advisor`) and calls `LLMClient.complete`, which returns an `LLMResponse` (text, `stop_reason` `end`, `max_tokens` or `other`, and the call record) or raises an `LLMError`. Nothing outside `app/llm/anthropic_provider.py` imports a vendor SDK. No endpoint uses it yet.

| Variable | Default | Meaning |
|---|---|---|
| `LLM_PROVIDER` | not set | `anthropic` or `fake`. Building a client without it is a configuration error |
| `LLM_MODEL` | `claude-opus-5-5` | Model name sent to the provider |
| `LLM_MODEL_VERSION` | the model name | Version label recorded with every call |
| `LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES` | 60, 2 | Per attempt; retries after the first attempt (0–10) |
| `LLM_MAX_TOKENS` | 16000 | Default output limit of a request |
| `LLM_EFFORT` | provider default | `low`, `medium`, `high`, `xhigh`, `max` |
| `LLM_REFUSAL_FALLBACK` | `true` | The Claude API runs a request the model declines on its default fallback model |
| `ANTHROPIC_API_KEY` | not set | Needed by `anthropic`; a secret, never logged or printed |

- **Providers.** `AnthropicProvider` uses the official `anthropic` SDK (Python 3.10+, installed with the backend on 3.10+; the Docker image has 3.12). Timeouts and retries are the SDK's: it retries connection errors, 408, 409, 429 and 5xx with backoff and honours `retry-after`, up to `LLM_MAX_RETRIES` times. `FakeProvider` (`app/llm/fake.py`) answers from a script of texts, replies, errors or functions and keeps every request; tests pass it to `build_client(provider=...)` or `LLMClient`. `LLM_PROVIDER=fake` gives canned replies, for running without an account.
- **Controlled errors.** Whatever fails ends as one of `LLMTimeout` (`timeout`), `LLMUnavailable` (`unavailable`), `LLMRateLimited` (`rate_limited`), `LLMConfigurationError` (`configuration`: missing key or SDK, 401, 402, 403, 404 unknown model), `LLMRequestRejected` (`rejected`: 400, 413, 422), `LLMRefused` (`refused`: the model declined) or `LLMError` (`internal`: anything unexpected, logged). Each has a `code`, `retryable` and a fixed `message`; the provider's own message is never passed on, only its class name in the record.
- **Recorded with every call**, success or failure (`CallRecord`): call id, purpose, provider, configured model and version, the model the provider reports as having served the call (differs when a fallback answered), outcome, start time, duration, tokens, stop reason, provider request id and error class. Never the prompt or the reply. The default `LogRecorder` writes one JSON line to the `pathly.llm` log; `MemoryRecorder` keeps them in a list for tests and evaluation runs. A recorder that fails is logged and does not fail the call.
- Tests: `tests/backend/test_llm_client.py` (fake provider, configuration) and `tests/backend/test_llm_anthropic.py` (the real SDK against a mock HTTP transport: request, reply, every error status, timeouts, retry counts); neither needs a key or the network.

## Advisor answers with citations (DIP-48) and refusal policy (DIP-49)
`POST /advisor/ask` (applicants only: 401 without a token, 403 for an administrator) with `{"question": "...", "programme_id": 1}` (`programme_id` optional). Code: `app/routers/advisor.py`, `app/services/advisor.py`, pure rules in `app/domain/advisor.py`, models in `app/schemas/advisor.py`.

1. **Mapping.** The question is redacted first (`app/domain/redaction.py`, shared with onboarding: e-mail, phone and identity numbers, introduced names). The programme is `programme_id`, or the one programme the question names (by name or slug; two names or none give no programme). `requirement_types` maps keywords to record kinds (`gpa_min`, `language_min`, `degree_required`, `exam_required`, `work_experience_min`, `documents_ready`, and `deadline`). Both are reported in `scope`.
2. **Retrieval.** `knowledge.search` (DIP-47, verified records inside their validity window, re-checked live) with the question's words joined by `or`, narrowed to the programme and the record kinds. If the kinds find nothing the search is widened to all kinds (`scope.widened`). Up to 5 passages.
3. **Model call.** One request (`purpose` `advisor`) holds the question and only those passages, each as `[C<chunk id>] text`, with rules: answer from the passages alone, end every statement with its `[C<id>]`, reply `NO_ANSWER` if they do not answer, make no eligibility verdict. If nothing verified is retrieved the model is **not called**.
4. **Citation check (old wording, see Guardrails below).** The reply is shown only if it cites at least one retrieved passage, cites no other id, writes every citation as `[C<number>]`, and every sentence with a number or date carries a citation, and it was not cut off. Otherwise one retry with the problem named; then a refusal.
5. **Response.** `status` is `answered`, or a refusal (`no_verified_sources`, `not_answerable`, `uncited`) with a fixed text, no sources and the programme's `official_url`. An answered response lists `sources` (the cited passages, in order of first citation): `chunk_id`, `text`, `source_url`, `source_title`, `source_tier`, `verified_at`, `valid_until`, `programme_id`, `kind`, `record_kind`. Every `[C<id>]` in the answer has an entry in `sources`.
6. **Errors.** 404 for an unknown `programme_id`; 503/502 when the language model is not configured, unavailable or fails (same body as onboarding, the call is recorded); 422 for a bad body (question 1–500 characters).

Limits: no rate limit; the keyword mapping is English only; the check proves the answer cites passages it was given, not that the model read them correctly. Tests: `tests/backend/test_advisor.py`.

### Guardrails (DIP-49)
`status` is `answered` or exactly one refusal reason. A refusal has a fixed text, no sources and nothing the model wrote. The reasons, in the order they are decided (`app/domain/guardrails.py`, `REASONS`):

| `status` | When | Model called? |
|---|---|---|
| `off_topic` | the question uses none of the vocabulary of admission (requirements, deadlines, documents, degrees, tests, ...) | no |
| `programme_not_in_catalogue` | it names a university or a degree programme the catalogue does not have (`MSc Robotics`, `Oxford University`, `BSc Data Science` when only the MSc exists). Skipped when `programme_id` is given | no |
| `record_conflict` / `record_stale` | no verified passage answers it, and the programme's record of the asked kind is in Conflict / Stale (a Verified record past its window counts as Stale). The text states the status, the last verification and validity dates and, for Conflict, the note; the old value is not repeated. Conflict is stated before Stale. The search is not widened to other kinds | no |
| `no_verified_sources` | nothing verified answers it and no Stale or Conflict record explains why (Unverified and Missing records give this) | no |
| `not_answerable` | the model, given the passages, replied `NO_ANSWER` | yes |
| `invalid_citation` | the answer cites no passage, a chunk that was not retrieved, or writes a citation other than `[C<number>]`; or a sentence with a number or date cites nothing | yes (one retry) |
| `unsupported_figure` | a number or date in a sentence is not stated by the passage(s) that sentence cites | yes (one retry) |
| `incomplete_answer` | the answer was cut off at the token limit | yes (one retry) |

- **Figures.** Numbers are compared by value (`6.5`, `6,5`, `6.50` are equal). Dates are read as `2027-02-01`, `1 February 2027`, `February 1, 2027`, `1st of February 2027`, `1 February` and `February 2027` and compared by day; a partial date must agree with a date of the passage; a bare year must be a year of a date or a number of the passage. Spelled-out numbers ("seven") are not read.
- **`notices`.** Stale or Conflict records of the programme (of the kinds asked about) are listed in `notices`, beside an answer too, so a verified answer never hides that another rule of the same kind is in Conflict.
- **Catalogue check.** Names are found by rule (`MSc X`, `Master's in X`, `X University`, `University of X`) and compared word by word with the catalogue's universities and with each programme's name, slug, field and level. A name the rules do not recognise, or a lower-case misspelling, can pass; the model is then still limited to the passages.
- **Topic check.** A vocabulary list: it turns away what is plainly something else (weather, jokes, instructions to ignore the rules). A question that merely contains an admission word is on topic; the passages decide whether it can be answered.
- Tests: `tests/backend/test_guardrails.py` (unit tests of every reason and of the figure and date rules), `tests/backend/test_advisor_refusals.py` (each reason through the endpoint, that the model is not called when it should not be).

## Advisor chat history (DIP-50)
Every answered or refused question of `POST /advisor/ask` is stored (`app/services/chat_history.py`, migration `20261218000100_create_conversations.sql`):

| Table | Holds | Rules the database enforces |
|---|---|---|
| `conversations` | Owner, `kind` (`advisor`; `onboarding` reserved), `started_at`, `updated_at` | Deleted with the user |
| `messages` | `author` (`user` or `assistant`), `body`, `status`, `refused`, `cited_chunk_ids`, `programme_id`, `call_id`, `at` | A question has no status, no refusal flag and no citations; an answer has a status, `refused` is true exactly when the status is not `answered`, and an answer cites chunks exactly when it is not refused; body 1–20 000 characters. Deleted with the conversation; the programme is set to null when the programme is deleted |

- **What is stored.** The question as the model saw it (redacted: e-mail, phone and identity numbers, introduced names), the answer text, `status`, `refused`, the cited chunk ids (in order of first citation, the same as `sources`), the programme of the scope and the model call id. `cited_chunk_ids` has no foreign key: chunks are rebuilt (DIP-47), so the ids are a record of what was cited, not a live link. Question and answer are written in one transaction.
- **Not stored.** A request that fails (422, 404, 502/503 from the model) stores nothing.
- **Conversations.** The response adds `conversation_id`, `question_id` and `answer_id`. Sending `conversation_id` adds the question to that conversation (404 if it is not the applicant's, checked before the model is called). Previous messages are **not** sent to the model: each question is answered on its own.
- **Endpoints** (applicants only): `GET /advisor/conversations` (newest first, with a title from the first question, up to 80 characters, and the number of messages), `GET /advisor/conversations/{id}` (messages in order), `DELETE /advisor/conversations/{id}` (204; 404 if not the applicant's), `DELETE /advisor/conversations` (204, deletes all of them).
- **With the account.** Deleting a user deletes their conversations and messages (foreign keys with `ON DELETE CASCADE`), so `DELETE /auth/me` (DIP-52) removes the chat history too.
- Tests: `tests/backend/test_advisor_history.py` (with the fake language model).

## Errors, logging, CORS and rate limits (DIP-51)
**Errors.** Every error is JSON `{"code", "message", "request_id", "detail"}` (`app/errors.py`, handlers in `app/main.py`): `code` is machine-readable (`unauthorized` 401, `forbidden` 403, `not_found` 404, `method_not_allowed` 405, `conflict` 409, `validation_error` 422, `rate_limited` 429, `internal_error` 500, `bad_gateway` 502, `service_unavailable` 503), `message` is for people, `request_id` matches the `X-Request-ID` header and the access log. `detail` is what the API returned before (a string, the validation errors without the submitted values, or an object such as the language model failure) and stays for existing clients. A 500 has no `detail` and never the exception text; a controlled failure (the advisor's model errors) keeps its own `code` (`unavailable`, `refused`, ...). A 429 has `Retry-After`.

**Logging.** One JSON line per log record on stderr for every `pathly.*` logger (`app/logging_config.py`, level from `LOG_LEVEL`). The access log (`pathly.access`, `app/middleware.py`) has `method`, `route` (the template: `/applications/{application_id}/roadmap`, never the real path), `status`, `duration_ms`, `request_id`. It has no query string, header, body, client address or account id. An unexpected exception is logged with its class and where it was raised, not its message (database messages can contain submitted values) and answers 500. A caller's `X-Request-ID` is kept if it is 8-64 letters, digits, `-` or `_`.

**CORS.** Only `FRONTEND_ORIGIN` (default `http://localhost:3000`; several origins separated by commas; `*` and anything that is not `scheme://host[:port]` is refused at start). Methods GET, POST, PUT, PATCH, DELETE; headers `Authorization`, `Content-Type`, `X-Request-ID`; no credentials (tokens travel in the `Authorization` header); `X-Request-ID` and `Retry-After` are exposed. Error responses, including 500, carry the CORS headers.

**Rate limits** (`app/ratelimit.py`): a sliding one-minute window. `POST /auth/register` and `POST /auth/login` share a limit of `RATE_LIMIT_AUTH_PER_MINUTE` (default 10) per client address; `POST /advisor/ask` is limited to `RATE_LIMIT_ADVISOR_PER_MINUTE` (default 20) per account, counted after the sign-in check, so unauthenticated requests do not use an account's allowance. 0 turns a limit off. Counters are in the memory of each worker and are never logged: with several workers the limit is per worker, and behind a reverse proxy the client address is the proxy's unless the server is set to trust its forwarded header. Use a gateway or a shared store for a hard global limit.

Tests: `tests/backend/test_api_hardening.py` (each error type, request id, the log without personal data, CORS allowed and refused, the limits).

## Account and data deletion (DIP-52)
`DELETE /auth/me` with `{"password": "..."}` (applicants only) deletes the account and everything stored about the applicant, at once and for good (`app/services/accounts.py`). It answers 204; afterwards the old token gets 401 everywhere and the e-mail can register again as a new, empty account.

- **What is deleted.** The `users` row, and by `ON DELETE CASCADE` in the same statement: `applicant_profiles`, `applications` with `application_checklist_ticks`, `eligibility_results`, `roadmaps`, `roadmap_tasks`, `roadmap_task_dependencies` and `reminders`, `onboarding_drafts` and `onboarding_extractions`, `conversations` and `messages`. One transaction: all of it or nothing.
- **Confirmation.** The password is asked again, so a token left on a shared computer cannot delete the account. A wrong password is 403 and deletes nothing; at most 10 attempts per account per minute (`RATE_LIMIT_AUTH_PER_MINUTE`), then 429.
- **Administrators** get 403: `verification_log` keeps who verified a record (`ON DELETE RESTRICT`), so an administrator account is removed by the operator, not by this endpoint.
- **Outside the database.** Nothing personal to delete: the access log has the route template, not the path or the account; the model call log has no prompt or reply; the rate-limit counters are in memory and expire after a minute. Database backups are outside the application; they keep a deleted account until they expire.
- **Tests** (`tests/backend/test_account_deletion.py`): an applicant uses every feature (profile, application, eligibility, checklist, roadmap and a done task, reminder, onboarding with the fake model, advisor questions and a refusal) while another applicant has data too; after deletion **every row of every table** is the same as before the account existed, and neither the e-mail nor a word only that applicant wrote appears anywhere. A schema test fails if a table that refers to applicant data is not deleted with it (any foreign key other than `verification_log.admin_id` that would block the deletion or leave rows behind).

## Freshness job (DIP-31)
`python -m app.jobs.freshness` runs once a day (the `jobs` service in `docker-compose.yml` loops it every 24 hours; in production use cron). Options: `--today YYYY-MM-DD` runs as if it were that day, `--skip-sources` skips the network part. It needs only `DATABASE_URL`.

1. **Expiry.** A Verified record whose last valid day is before today becomes Stale. The last valid day is `valid_until`, or by default 180 days after `verified_at` for a requirement and the end of the admission cycle (31 August; a cycle runs 1 September to 31 August) for a deadline (`app/domain/freshness.py`). Each requirement change is written to `verification_log` with `actor = 'system'` and no `admin_id`; deadline changes are only reported, because the log has no place for deadlines yet.
2. **Source change.** Every source with an archived snapshot (`source_snapshots`, DIP-32) is downloaded and fingerprinted (SHA-256 of the visible text, so markup and whitespace changes do not count). The result is stored in `last_hash`. When it differs from the fingerprint of the latest snapshot, every record of that source that is not Missing gets `source_changed_at`. An unreachable page changes nothing and is reported.

Any status change by an administrator clears `source_changed_at`. To re-verify after a change, archive the page again (DIP-32); the new snapshot is then the baseline, so the same page is not flagged again. A second run on the same day changes nothing.

The fetcher (`app/jobs/fetch.py`) only requests `http`/`https` URLs whose host resolves to public addresses, checks every redirect again, and stops after 15 seconds or 5 MB. DNS rebinding between the check and the request is not covered.

Tests: `tests/backend/test_freshness_job.py` (time travel to Stale for requirements and deadlines, changed and unchanged hashes, unreachable pages, re-verification, the command line on its own connection) and `tests/backend/test_freshness_rules.py` (dates, fingerprints, address checks).

## Source archive (DIP-32)
`source_snapshots` stores a copy of each official page or document used as a source: the content as retrieved (`BYTEA`, up to 5 MB; HTML, PDF or plain text), `content_type`, `retrieved_at`, `content_sha256` and the text `fingerprint` the daily job compares with. The database checks that `content_sha256` is the SHA-256 of `content`. A source with snapshots cannot be deleted, and neither can a snapshot a requirement points to.

`SourceArchive(conn)` in `app/services/source_archive.py`:
| Method | Does |
|---|---|
| `archive(source_id)` | Downloads the source URL (same safe fetcher as the daily job) and stores it |
| `store(source_id, content, content_type)` | Stores content the administrator already has, for example a PDF |
| `latest(source_id)`, `content(snapshot_id)` | The newest snapshot; the stored bytes and media type |
| `evidence(requirement_id)` | Source URL and tier, and the snapshot the requirement was verified against |

Tracing: `requirements.snapshot_id` points to a snapshot of the requirement's own source (composite foreign key), and a CHECK makes it required for every Verified requirement. `VerificationService` sets it to the latest snapshot of the source when verifying, and refuses when the source has no snapshot or the daily job has seen a newer version of the page. Stale and Conflict keep the snapshot; Unverified and Missing drop it. Storing a snapshot also sets the source's `last_hash`. Tests: `tests/backend/test_source_archive.py`.

## Roadmap endpoints and recomputation (DIP-41)
`GET /applications/{application_id}/roadmap` and `PATCH /roadmap/tasks/{task_id}` (body `{"done": true|false}`) are for the applicant who owns the application (401 without a token, 403 for an administrator, 404 for an unknown id or someone else's). Code: `app/routers/roadmap.py`, `app/services/roadmaps.py`, `app/schemas/roadmap.py`; migration `20261214000100_version_roadmaps.sql`.

- **Inputs.** The same as the eligibility report: the stored profile, the programme's requirements run through the matching engine, and the programme's application and documents deadlines (a verified one first, then the earliest) go into `generate`. The first `GET` creates version 1; a task `due_date` is null and `date_status` is `to_verify` when no verified deadline exists.
- **Versions.** Each recomputation generates the plan again and compares it with the current version (every field of every task except `done`). The same plan changes nothing, so a profile edit that does not matter adds no version. A different plan becomes version N+1 and the old version is left exactly as it was (`is_current` false); the task ids of the new version are new.
- **Completed tasks are kept.** A task done in the old version is done in the new one when the plan still has a task with the same `key` (for example `req-12-take`, `doc-cv`). When the plan no longer asks for it (the gap was closed), it is copied into the new version with `kept: true`, so finished work never disappears. A kept task cannot be changed (409). A kept task whose gap comes back is an ordinary done task again.
- **Triggers.** `PUT /profile` recomputes every roadmap of the applicant; `PATCH /roadmap/tasks/{id}` saves the flag and recomputes; `PATCH /admin/requirements/{id}/status` recomputes the roadmaps of every application to that programme. All run in the request's transaction, and only for applications that already have a roadmap. A plan the generator rejects is logged and the current version stays.
- **Old ids.** A `PATCH` on a task of an older version is a 409 ("read it again").
- Not triggered yet: catalogue edits (`/admin/...` CRUD), deadline changes, and the daily freshness job. The next recompute (any trigger above) picks them up, because statuses are evaluated for the day of the recompute. Tests: `tests/backend/test_roadmap_api.py`.

## Applications, shortlist and checklist (DIP-42)
All routes are for the applicant who owns the application (401 without a token, 403 for an administrator, 404 for an unknown id or someone else's). Code: `app/routers/applications.py`, `app/services/applications.py`, `app/domain/applications.py` (pure rules), `app/schemas/applications.py`; migration `20261215000100_add_application_status_and_checklist.sql`.

| Route | Does |
|---|---|
| `POST /applications` `{"programme_id"}` | Shortlists a programme (201, status `shortlisted`) and recomputes the applicant's eligibility results; 404 for an unknown programme; 409 with `application_id` when it is already in the shortlist |
| `GET /applications[?status=...]` | The applicant's applications, newest first, each with its programme and `next_statuses`; `status` may repeat (`?status=shortlisted` is the shortlist) |
| `GET /applications/{id}` | One application |
| `PATCH /applications/{id}` `{"status"}` | Changes the status if the change is allowed (409 otherwise, with the allowed ones); the same status changes nothing; `status_changed_at` is set on a change |
| `DELETE /applications/{id}` | 204; removes it with its results, roadmap and ticks |
| `GET /applications/{id}/checklist[?pathway=...]` | The checklist with `total` and `done` |
| `PUT /applications/{id}/checklist/{item_key}` `{"done"}` | Ticks or unticks one item; 404 for a key that is not on the current checklist |

- **Statuses.** `shortlisted -> preparing -> submitted -> accepted -> enrolled`; `submitted -> rejected`; `preparing -> shortlisted`; every open status may become `withdrawn`; `withdrawn` and `rejected` may go back to `shortlisted`; `enrolled` is final. Pathly does not submit anything: the status is what the applicant reports. The row is locked while the change is checked, so two changes at once cannot skip a step. The migration turns `enrolled = true` into the `enrolled` status, and its down part turns it back.
- **Checklist.** Built from the programme's requirements on every read, so it follows them when the administrator adds, edits or removes one: one item per requirement (`req-<id>`, with the rule, the record status today, the verification text and the source), the programme's `documents_ready` requirements as documents, then the standard documents every application needs (`doc-passport`, `doc-transcript`, `doc-recommendations`, `doc-cv`, `doc-motivation`, `doc-translation`, the same list the roadmap uses). An item whose record is not Verified today has `to_verify: true`. Only the ticks are stored; a tick on a requirement that was removed no longer counts.
- Ticks and roadmap tasks are separate: ticking `doc-cv` does not mark the roadmap task `doc-cv` done. Tests: `tests/backend/test_applications_api.py`, `tests/backend/test_application_rules.py`.

## Applicant profile API and eligibility recomputation (DIP-36)
`GET /profile` and `PUT /profile`, applicant role only (administrators get 403). GET returns the stored profile, or an empty one with `updated_at: null`. PUT replaces the whole profile (a field left out becomes empty) and answers with the stored profile.

| Field | Accepted values (anything else is 422) |
|---|---|
| `current_degree` / `target_level` | `high_school`, `bachelor`, `master` / `bachelor`, `master`, `phd` |
| `gpa` | `{"value", "scale"}`; scale 4, 4.3, 5, 10, 20 or 100; 0 ≤ value ≤ scale |
| `language_tests` | Up to one entry per test: `{"test": "ielts" or "toefl", "score", "planned", "sections"}`; a score or `planned`; IELTS 0–9 in steps of 0.5; TOEFL iBT whole numbers 0–120, sections 0–30 |
| `target_countries`, `field` | 2–100 characters per country (trimmed, duplicates dropped, at most 20); field 1–200 characters |
| `intake`, `budget_usd` | `"Spring 2027"`, `"Summer 2027"`, `"Fall 2027"`; whole USD 0–10,000,000 |
| `exams`, `work_years`, `work_field`, `funding`, `documents_ready` | `{"name", "state": passed or planned}` once per name; 0–60 with one decimal; `same`, `related`, `other`; `self`, `scholarship`, `unsure`; true or false |

Unknown keys are refused. A 422 lists the field and the reason, without the submitted values. The table enforces the GPA scale as well (`gpa` and `gpa_scale` together, value within the scale).

In the same transaction PUT recomputes `eligibility_results` for every application of the applicant (`app/services/eligibility.py`) with the rules in `app/domain/eligibility.py`, a port of `src/frontend/lib/eligibility.ts`: a record that is not Verified today is Unknown with the reason; otherwise Met, Not met, Pending or Unknown with an explanation. New in the backend: a GPA on a scale other than 4.0 is Unknown, because scales are not converted automatically (like IELTS and TOEFL). Tests: `tests/backend/test_profile_api.py`, `tests/backend/test_eligibility_rules.py`.

## Reliability and fault injection (DIP-74)
`tests/backend/test_fault_injection.py` breaks the database, the language model and the input on purpose and checks that the API answers with a controlled error and loses nothing.

| Fault | Answer |
| --- | --- |
| Database unreachable, connection lost, query cancelled, server shutdown, pool exhausted or closed (`psycopg.OperationalError`, `InterfaceError`, `PoolTimeout`, `PoolClosed`) | 503 `database_unavailable`, `Retry-After: 5`, "Nothing was saved. Try again shortly." `/health` and `/docs` keep answering. |
| A value the database cannot store (`psycopg.DataError`, for example a NUL byte) | 422 `validation_error` |
| Language model timeout, unavailable, rate limited, not configured | 503 (`timeout`, `unavailable`, `rate_limited`, `configuration`); nothing is stored |
| Language model rejects the request or refuses | 502 (`invalid_output`, `refused`); nothing is stored |
| Unusable model answer (no JSON, wrong types, `1e999`, invented citations) | Rejected values are listed for the applicant, or 502; a profile is never saved without the applicant's confirmation |

How the database faults are made: a connection class raises the error at statement N (every position of every write is tried in turn) or when `COMMIT` runs. After each failed attempt a snapshot of every table must equal the one before it, and a retry must succeed.

**Commit before the response.** Routes use `Depends(get_conn, scope="function")`. With the default scope (FastAPI 0.118+) the dependency exits after the response is sent, so a failed `COMMIT` still answered 200 and the data was lost; the fault test showed this for 12 of 13 write endpoints. Hence FastAPI >= 0.121 (the `scope` argument). Keep the argument on every new route; the write sweep fails without it.

**Manual entry.** When the model is down the onboarding chat (`lib/onboarding.ts`, `extractionFailure`) shows that the model is unavailable and links to the profile form (`PUT /profile` still works, which the test checks). A database outage does not offer the form, because it could not save either.

## Layout
| Path | Content |
|---|---|
| `app/main.py` | FastAPI app, `GET /health` (liveness) and `GET /health/db` (readiness) |
| `app/config.py` | Settings from environment variables |
| `app/domain/records.py` | `Requirement`, `Deadline`, `Source` and the status rules |
| `app/domain/verification.py` | Allowed status transitions and their rules |
| `app/domain/freshness.py` | Default validity, admission cycle end, page fingerprint |
| `app/jobs/freshness.py` | Daily job: expiry to Stale and source change flags (`python -m app.jobs.freshness`) |
| `app/jobs/fetch.py` | Safe page download for the source check |
| `app/services/source_archive.py` | `SourceArchive`: snapshots of source pages and the evidence behind a requirement |
| `app/domain/roadmap.py` | Roadmap generator: tasks from gaps, dates from deadlines, topological order and the deadline check |
| `app/domain/onboarding.py`, `app/services/onboarding.py`, `app/routers/onboarding.py` | Onboarding extraction: redaction, prompt, validation, follow-up questions; drafts and confirmation (DIP-45) |
| `app/services/profiles.py` | Saving the profile and recomputing eligibility and roadmaps (`PUT /profile` and the onboarding confirmation) |
| `app/llm/` | LLM client: neutral types and errors, `LLMClient`, settings, the Claude API provider and the fake (DIP-44) |
| `app/domain/reminders.py`, `app/jobs/reminders.py`, `app/services/email.py` | E-mail reminders: rules, the daily job, the e-mail service interface (DIP-43) |
| `app/domain/advisor.py`, `app/services/advisor.py`, `app/routers/advisor.py` | Advisor answers: mapping, retrieval and the model call (DIP-48); `app/domain/guardrails.py`: refusal policy and answer validation (DIP-49); `app/domain/redaction.py` is the shared redaction |
| `app/services/accounts.py` | Deleting an applicant account and all of its data (DIP-52) |
| `app/services/chat_history.py` | Advisor chat history: storing questions and answers, listing and deleting conversations (DIP-50) |
| `app/domain/knowledge.py`, `app/services/knowledge.py`, `app/jobs/knowledge.py` | Knowledge chunk builder and verified-only full-text retrieval (DIP-47) |
| `app/services/roadmaps.py` | Saving a generated roadmap as a version, carrying done tasks over, recomputation triggers (DIP-41) |
| `app/domain/matching/` | Matching engine: operators, normalisation, evaluation steps and explanations; `describe.py` and `summary.py` for the eligibility report |
| `app/routers/applications.py` | Shortlist, status and checklist routes (DIP-42) and `GET /applications/{id}/eligibility` |
| `app/domain/applications.py`, `app/services/applications.py`, `app/schemas/applications.py` | Status transitions and the checklist builder; their storage; the request and response models (DIP-42) |
| `app/services/eligibility_report.py` | Builds the eligibility report from the profile and the programme's records |
| `app/domain/eligibility.py` | Eligibility rules (port of the frontend rules) |
| `app/schemas/profile.py`, `app/repositories/profiles.py`, `app/routers/profile.py` | Profile API: validation, storage, `GET`/`PUT /profile` |
| `app/services/eligibility.py` | Recomputes `eligibility_results` for a user's applications |
| `app/services/verification.py` | `VerificationService`: status change and `verification_log` entry in one transaction |
| `app/security.py` | Password hashing and JWT creation and checking |
| `app/routers/auth.py` | `/auth/register`, `/auth/login`, `/auth/me`, `get_current_user`, `require_roles` |
| `app/routers/admin.py` | `/admin/users`, `/admin/queue`, `/admin/requirements/{id}/status` and `/log`, administrator only |
| `app/routers/programmes.py` | Public `GET /programs` and `GET /programs/{id}` |
| `app/repositories/programmes.py` | Reads for the public catalogue; `records.py` builds the domain records from rows |
| `app/routers/catalogue.py` | Catalogue CRUD for universities, sources, programmes, requirements and deadlines |
| `app/services/catalogue.py` | `CatalogueService`: the SQL and the status rules on edit |
| `app/schemas/catalogue.py` | Request and response models with the validation |
| `app/repositories/verification_queue.py` | Reads for the queue and the history of one requirement |
| `app/errors.py`, `app/middleware.py`, `app/logging_config.py`, `app/ratelimit.py` | Uniform errors, request id and access log, JSON logging, rate limits (DIP-51) |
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

## Lint and type check (DIP-69)
```
ruff check --config src/backend/pyproject.toml src/backend tests src/frontend/scripts   # from the repository root
cd src/backend && mypy app                                                               # Python 3.10 or newer
```
CI runs both on every pull request. `mypy.ini` lists, by module, the error codes that existed when the check was added; new modules and all other codes are checked in full. Remove entries as modules are fixed, do not add them.

## Adding a migration
Create `db/migrations/<timestamp>_<name>.sql` with both parts:
```
-- migrate:up
CREATE TABLE ...;

-- migrate:down
DROP TABLE ...;
```
`test_migrations.py` checks that every file has both parts and that all migrations apply and roll back on an empty database.
