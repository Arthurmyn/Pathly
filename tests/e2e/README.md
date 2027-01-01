# End-to-end tests (DIP-71)

Playwright runs the three key scenarios in Google Chrome against the built website, the API and PostgreSQL.

| File | Scenario | Checks |
|---|---|---|
| `s1-onboarding.spec.ts` | S1: a new applicant creates a profile | Sign-up; the chat fills the proposal and asks for what is missing; nothing is saved before confirmation; a corrected value is the one saved |
| `s2-eligibility-roadmap.spec.ts` | S2: eligibility and roadmap | Requirements with status, source and date; the four outcomes; a record that is not Verified is never Met; a reason for each gap; dates counted from the Verified deadline; a finished task stays finished |
| `s3-advisor.spec.ts` | S3: the advisor | An answer with its source and verification date; a refusal without a verified source; a refusal that names a record in Conflict; the answer is readable in a 1280 x 620 window (DIP-76) |

## Run
Needs Google Chrome, Node.js, Python 3.10 or newer with the backend installed (`pip install -e src/backend`) and PostgreSQL 16 on this computer:
```
docker run -d --name pathly-e2e-db -e POSTGRES_PASSWORD=e2e-only -e POSTGRES_DB=pathly_e2e -p 127.0.0.1:55432:5432 postgres:16

cd src/frontend
npm ci
E2E_DATABASE_URL=postgresql://postgres:e2e-only@localhost:55432/pathly_e2e npm run e2e
```
Playwright builds the website and starts both servers itself. The build replaces `src/frontend/.next`; run `npm run build` again before using that folder for anything else.

| Variable | Default | Meaning |
|---|---|---|
| `E2E_DATABASE_URL` | none, required | A database on localhost. The schema `pathly_e2e` in it is dropped and built again at every start |
| `E2E_PYTHON` | `python3` | Python with the backend installed |
| `E2E_API_PORT`, `E2E_WEB_PORT` | 8177, 3177 | Ports of the two servers |

After a failure, `src/frontend/test-results/` holds a screenshot and a trace (`npx playwright show-trace <trace.zip>`).

## What is real and what is replaced
`server.py` starts the real API and replaces three things:
- **Data:** the synthetic edge cases of DIP-57, not the pilot programmes, so updating the pilot data does not break the tests.
- **Day:** the dataset's evaluation day (15 January 2027), in the API and in the browser, so records do not expire.
- **Language model:** a script that answers by keywords. Redaction, validation, retrieval, the citation check and refusals are the real code.

So these tests do not measure how well a real model reads applicants or answers questions; that is the AI evaluation in [docs/evaluation.md](../../docs/evaluation.md). They also do not run against the deployed site.
