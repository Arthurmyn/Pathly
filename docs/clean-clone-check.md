# Clean-clone installation check (DIP-79)

On 1 January 2027 the README of `main` (commit `fa0d3c8`) was followed on a fresh `git clone`, with nothing from the developer's working copy: configure, start, migrate, seed, run the tests, open the frontend. Then the corrected README was followed again on a second fresh clone of the branch; every step worked.

Machine: macOS, Docker Desktop 29, Node.js 24, Python 3.14, and a PostgreSQL 17 of the computer already using port 5432. Not tested: Windows, Linux, Python 3.9 to 3.11.

## Gaps found in the old README and what was done

| # | What happened when following the old README | Fix |
|---|---|---|
| 1 | `docker compose up --build` started the database, but the backend exited at once: `JWT_SECRET must be a random string of at least 32 characters`. The README said only "set a local password" | Step 1 says to set `JWT_SECRET` and shows the command |
| 2 | Port 5432 was taken by another PostgreSQL: `ports are not available`. Nothing in the README said what to do | Requirements name the three ports and `POSTGRES_PORT` / `BACKEND_PORT` |
| 3 | `npm install` changed `package-lock.json` in a clean clone | `npm ci` |
| 4 | "Open `/login` and continue as applicant or administrator (the sign-in is simulated)": there is no such button, sign-in is real | Create an account at `/register`; the README says how to make an administrator |
| 5 | The pilot data was only mentioned in another section, and the advisor's passages (`app.jobs.knowledge`) in no README of the root | Step 3: seed, knowledge step and a check that prints `"total": 20` |
| 6 | `pip install -e "src/backend[dev]"` was refused (PEP 668, externally managed Python) | A virtual environment in step 5 |
| 7 | `mypy app` failed on Python 3.14 (`ipv4_mapped` on `IPv4Address`), although CI on 3.12 passed | Fixed in `app/jobs/fetch.py` (`isinstance` instead of `.version`), same behaviour |
| 8 | The local `docker-compose.yml` did not pass the language model settings to the backend, and `.env.example` held two unused names (`LLM_API_KEY`, `EMAIL_API_KEY`). The AI features could not be switched on locally | The compose file passes `LLM_PROVIDER`, `ANTHROPIC_API_KEY`, `LLM_MODEL`; `.env.example` lists them; the README says what happens without a key (503, the form still works) |
| 9 | The lint command omitted `scripts`, which CI checks | Added |
| 10 | The status section and the list of limits described October 2026 ("not started: connection of the frontend to the backend", "the chats use scripted replies") | Status updated |
| 11 | `docker compose ps` does not show the `migrate` service, which has exited | The README uses `ps -a` |

## Result of the second run (corrected README)

| Step | Result |
|---|---|
| `docker compose up --build -d` | db healthy, backend up, migrate exited 0; 24 migrations applied; `/health/db` ok |
| Seed and knowledge step | 20 universities, 20 programmes, 126 requirements, 20 deadlines; 8 knowledge chunks; running the seed again is safe |
| `npm ci`, `npm run dev` | `/programs` shows the 20 programmes; register and log in work in Chrome without errors |
| `npm test`, `lint`, `typecheck`, `build` | 222 tests passed; the rest clean |
| `pytest tests/backend tests/scripts` | 2055 passed (one run failed on a README line the secret scan took for a password; fixed) |
| `ruff`, `mypy app` | clean |
| Administrator | The SQL in the README makes the account an administrator; `/auth/me` shows the role |
| AI features without a key | `POST /onboarding/extract` answers 503 `configuration` as described |

Not run from the README: a language model call with a real key, and the end-to-end and accessibility tests (see [tests/README.md](../tests/README.md)).
