# Security checklist and review results (DIP-72)

Review of the repository at commit `8e1e00a` (main after DIP-71), done on 2027-01-01. Scope: role checks, tokens, input validation, secrets and dependencies, plus the deployment files that decide how these work in production. Method: reading the code, running the automated scans below, and the tests named in the evidence column. This is a review by the project team, not a penetration test.

## Result in one paragraph

No high or critical finding was open at the start or at the end of the review, and all scans are clean apart from one advisory in a development tool (S-1). Four low or medium hardening changes were made (S-2 to S-5), and a secret scan and a dependency audit now run in CI. Six points are open on purpose and are listed at the end with their reasons.

## How to repeat the scans

| Scan | Command | Result on 2027-01-01 |
|---|---|---|
| Secret scan of every tracked file | `python3 scripts/secret_scan.py` (also `pytest tests/scripts/test_secret_scan.py`, which runs in the Backend CI job) | 431 files, 0 findings |
| Secret scan of the whole git history (347 commits, all branches) | `git grep -I -n -i -E '<key patterns>' $(git rev-list --all)` with patterns for private keys, AWS, Anthropic/OpenAI, GitHub, Slack and Google keys and `password/secret/token = <16+ characters>` | Only placeholders (`change-me`, `your-llm-api-key`), test fakes (`sk-ant-test-not-real`) and code that names a password field. No `.env` file, key file or certificate was ever committed (`git log --all --name-only`: only `.env.example`). |
| Generic secret detector | `detect-secrets scan --all-files` on tracked files | Hits are placeholders (`.env.example`, the throw-away CI database password `ci-only`), interface texts that contain the word "password", and SHA-256 hashes in `docs/snapshots/manifest.json`. No real secret. |
| Backend runtime dependencies | `pip-audit -r <pip freeze of a clean install of src/backend>` | 58 packages, no known vulnerabilities |
| Backend development dependencies | `pip-audit` in the development environment | 1 advisory: pytest 8.4.2, PYSEC-2026-1845 (S-1) |
| Frontend dependencies | `npm audit` and `npm audit --omit=dev` in `src/frontend` | 0 vulnerabilities (info, low, moderate, high, critical: all 0) |

CI: `.github/workflows/security.yml` runs the two dependency audits on every pull request, on `main` and every Monday (a new advisory can appear for a package that did not change). It is not a required check of `main`. The frontend audit fails the job on high and critical findings.

## Checklist

Result: **Pass** = checked, nothing to fix. **Fixed** = a change in this task. **Open** = known and accepted for now, see "Open points".

### 1. Role checks

| # | Check | Evidence | Result |
|---|---|---|---|
| 1.1 | Every route is public on purpose or has a role guard | `tests/backend/test_access_control.py` lists every route; `test_every_route_is_public_or_has_a_role_guard`; the public list is `/health`, `/health/db`, `POST /auth/register`, `POST /auth/login`, `GET /programs`, `GET /programs/{id}` | Pass |
| 1.2 | No token is 401, a wrong role is 403, for every guarded route | `test_access_control.py` and `tests/backend/test_api_endpoints.py::test_role_checks` (DIP-70) | Pass |
| 1.3 | The role is read from the database on every request, not trusted from the token | `get_current_user` in `app/routers/auth.py` loads the account by the token's `sub`; a token for a deleted account is 401 (`test_a_token_for_an_account_that_does_not_exist_is_401`) | Pass |
| 1.4 | An applicant cannot make themselves an administrator | `POST /auth/register` ignores a `role` in the body (case in `test_api_endpoints.py`); there is no endpoint that changes a role | Pass |
| 1.5 | An applicant cannot read or change another applicant's data | Applications, eligibility, roadmap, checklist, chats and onboarding answer 404 for another account's ids (`test_api_endpoints.py`, `test_applications_api.py`, `test_advisor_history.py`) | Pass |
| 1.6 | Administrators cannot use applicant-only endpoints and the reverse | Same tests: 403 for the other role | Pass |
| 1.7 | The frontend hides what a role cannot use | `components/require-role.tsx` guards `/app` and `/admin`; this is a convenience only, the API enforces the roles (1.1 to 1.6) | Pass |

### 2. Tokens and passwords

| # | Check | Evidence | Result |
|---|---|---|---|
| 2.1 | Passwords are hashed with a slow, salted function | scrypt N=2^15, r=8, p=3, a fresh 16-byte salt, parameters stored with the hash (`app/security.py`); `test_auth.py` | Pass |
| 2.2 | Passwords are never logged or returned | `SecretStr` in the request models; no password in the response models; log tests in `test_api_hardening.py` | Pass |
| 2.3 | Login does not reveal whether an e-mail exists | Same 401 text, and a dummy hash is checked for an unknown e-mail so the time is the same (`DUMMY_HASH`) | Pass |
| 2.4 | The token algorithm is fixed and the claims are required | `algorithms=["HS256"]` (so `alg: none` is refused); `exp`, `iat` and `sub` required; expired and forged tokens are 401 (`test_auth.py`, `test_an_expired_token_is_401`) | Pass |
| 2.5 | The signing key comes from the environment and is strong | `JWT_SECRET` has no default, at least 32 characters, `change-me…` is refused at start (`app/config.py`); compose files fail without it (`${JWT_SECRET:?…}`) | Pass |
| 2.6 | Tokens are short-lived | 30 minutes by default (`ACCESS_TOKEN_MINUTES`) | Pass |
| 2.7 | Deleting an account needs the password again | `DELETE /auth/me` takes the password (403 for a wrong one, 422 without it); `test_api_endpoints.py`, `test_account_deletion.py` | Pass |
| 2.8 | Brute force on register and login is slowed | 10 requests per minute per client address (`app/ratelimit.py`); the advisor is limited per account | Pass, with a limit (O-3) |
| 2.9 | Where the browser keeps the token | `sessionStorage` of the tab, not `localStorage` and not a cookie; it ends with the tab and with the 30 minutes | Open (O-2) |

### 3. Input validation

| # | Check | Evidence | Result |
|---|---|---|---|
| 3.1 | Every request body is a typed model with limits | pydantic models with length limits, enums and ranges; unknown fields are refused (`extra="forbid"`, 7 models); 422 cases for every body endpoint in `test_api_endpoints.py` | Pass |
| 3.2 | SQL is parameterised | All values go through `%s` parameters. The only dynamic parts are table and column names, built with `psycopg.sql.Identifier` from fixed tables (`_RETURN[table]`) and two constant query fragments; a search for `execute(f"…")` finds none | Pass |
| 3.3 | URLs entered by an administrator are http(s) only | `Url` pattern `^https?://\S+$`, 2048 characters (`app/schemas/catalogue.py`), so a `javascript:` link cannot be stored; the frontend opens them with `rel="noreferrer noopener"` | Pass |
| 3.4 | The server does not fetch internal addresses (SSRF) | `app/jobs/fetch.py`: http(s) only, every resolved address must be public (loopback, private, link-local and IPv4-mapped addresses are refused), redirects are followed by hand and re-checked, 5 MB limit, 15 s timeout | Pass, with a limit (O-5) |
| 3.5 | Request size is limited | Caddy limits the API body to 1 MB (`deploy/Caddyfile`); text fields have their own limits (question 500, onboarding text 4000) | Pass |
| 3.6 | Errors do not leak internals | A 500 carries only "An internal error occurred" and a request id; details go to the log (`app/errors.py`, `test_api_hardening.py`) | Pass |
| 3.7 | The browser is told which origins may call the API | Exact origins only from `FRONTEND_ORIGIN`; `*` and anything that is not `scheme://host[:port]` is refused at start; no credentials (`app/config.py`, `test_api_hardening.py`) | Pass |
| 3.8 | No script injection in the frontend | No `dangerouslySetInnerHTML`, `innerHTML`, `eval` or `new Function` in `src/frontend` (searched); React escapes text | Pass |
| 3.9 | The language model cannot be used to reach other people's data or to invent facts | E-mails, phone and identity numbers and names are removed before the text reaches the model; the advisor answers only from verified records and refuses without a valid citation (`app/domain/guardrails.py`, `test_guardrails.py`, `test_advisor_refusals.py`); the model has no tools and no database access | Pass |

### 4. Secrets

| # | Check | Evidence | Result |
|---|---|---|---|
| 4.1 | No secret in the repository or its history | Scans above | Pass |
| 4.2 | `.env` files are ignored, only placeholders are committed | `.gitignore` lists `.env` and `.env.*`; `.env.example` holds placeholders | Pass |
| 4.3 | A scan keeps it that way | `scripts/secret_scan.py` and `tests/scripts/test_secret_scan.py` (runs in the Backend CI job, so a pull request with a key in it fails) | Fixed (new) |
| 4.4 | CI does not hold real secrets | The CI database password `ci-only` belongs to a throw-away service container; workflows have `permissions: contents: read` and `persist-credentials: false` | Pass |
| 4.5 | Secrets come from the environment | `DATABASE_URL`, `JWT_SECRET`, `ANTHROPIC_API_KEY` and the SMTP password are read from the environment; `deploy/` fails to start without `JWT_SECRET` and `POSTGRES_PASSWORD` | Pass |

### 5. Dependencies

| # | Check | Evidence | Result |
|---|---|---|---|
| 5.1 | Runtime Python dependencies have no known vulnerability | `pip-audit`: none in 58 packages | Pass |
| 5.2 | Frontend dependencies have no known vulnerability | `npm audit`: 0 | Pass |
| 5.3 | Development tools | pytest 8.4.2, PYSEC-2026-1845 (local users can interfere through the predictable `/tmp/pytest-of-<user>` folder). Only developer machines and CI runners run pytest, they are single-user, and no fixed version supports the Python 3.9 the project still allows. Not high. | Accepted (S-1) |
| 5.4 | Versions are pinned to a range and the frontend has a lock file | `pyproject.toml` ranges; `package-lock.json` with `npm ci` in CI and Docker | Pass |
| 5.5 | Audits run again when an advisory appears | `.github/workflows/security.yml`, weekly | Fixed (new) |

### 6. Deployment

| # | Check | Evidence | Result |
|---|---|---|---|
| 6.1 | Only the proxy is reachable from outside in production | `deploy/docker-compose.yml`: only Caddy publishes ports; database and applications are on the internal network | Pass |
| 6.2 | HTTPS with HSTS, no server banner | `deploy/Caddyfile` | Pass |
| 6.3 | Frontend container does not run as root | `USER node` in `src/frontend/Dockerfile` | Pass |
| 6.4 | Backend container does not run as root | It did (S-2). It now runs as the system user `pathly` (`src/backend/Dockerfile`). | Fixed |
| 6.5 | The local compose file does not expose the database to the network | It published PostgreSQL and the API on all interfaces (S-3). They are now bound to `127.0.0.1`. | Fixed |
| 6.6 | The API answers only JSON and cannot be framed or cached | Added `X-Frame-Options`, `Referrer-Policy: no-referrer`, a `default-src 'none'` content security policy and `Cache-Control: no-store` for the API domain (S-4) | Fixed |
| 6.7 | Security headers on the website | `Strict-Transport-Security`, `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`. There is no content security policy for the website. | Open (O-1) |
| 6.8 | The client address for rate limits is trusted only behind the proxy | `--forwarded-allow-ips "*"` is set only in `deploy/`, where only Caddy can reach the backend and Caddy replaces `X-Forwarded-For` | Pass |

## Findings

| ID | Severity | Finding | Status |
|---|---|---|---|
| S-1 | Low (development tool only) | pytest 8.4.2: PYSEC-2026-1845 | Accepted, reasons in 5.3 |
| S-2 | Medium | The backend image ran as root | Fixed: `USER pathly` |
| S-3 | Medium | `docker compose up` published PostgreSQL (with the password from `.env`) and the API on every network interface | Fixed: `127.0.0.1` |
| S-4 | Low | The API domain lacked framing, referrer and cache headers | Fixed in `deploy/Caddyfile` |
| S-5 | Low | No automated secret scan or dependency audit | Fixed: `scripts/secret_scan.py`, `security.yml` |

No finding was rated high or critical.

## Open points

| ID | Severity | Point | Why it is open, and what would close it |
|---|---|---|---|
| O-1 | Medium | The website has no Content-Security-Policy | Next.js writes inline scripts, so a useful policy needs nonces and testing on the deployed site. It would limit the damage of an injected script (see O-2). |
| O-2 | Medium | The access token is in `sessionStorage`, readable by any script on the page | The site has no known injection (3.8) and the token lives 30 minutes. An HttpOnly cookie would need CSRF protection and a change in the client; decide together with O-1. |
| O-3 | Low | Rate limits are per client address and per worker, in memory; there is no lock-out per account | Enough for one worker behind one proxy. A gateway or a shared store is needed before several workers. |
| O-4 | Low | The API documentation (`/docs`, `/openapi.json`) is public on the API domain | It describes only what the public API already shows. It could be switched off in production. |
| O-5 | Low | The source checker resolves a host name, checks it, and fetches it again (a DNS answer could change between the two) | Only administrators choose the URLs. Pinning the checked address in the connection would close it. |
| O-6 | Info | The backend image change (S-2) and the Caddy headers (S-4) were not run in a container: the Docker daemon was not running on the reviewer's machine | Run `docker compose build backend && docker compose run --rm backend id` and check the headers with `curl -I` after the next deployment. |

## Sign-off

The scans and the code review above were done by an automated assistant working for the team and have not been checked by a second person. A team member must read the open points, decide on O-1 and O-2, and sign here.

| Reviewer | Date | Decision on the open points |
|---|---|---|
| | | |
