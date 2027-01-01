# tests

Automated tests and supporting test materials.

| Path | Content | How to run |
|---|---|---|
| `backend/` | Health endpoints, SQL migrations (apply and roll back), repository tests against a real PostgreSQL | `pytest tests/backend` with `DATABASE_URL` set; see [src/backend/README.md](../src/backend/README.md) |
| `frontend/` | Unit tests of the domain logic: status life cycle, eligibility rules, roadmap generation, intake options, imported Bolashak data, user search | `cd src/frontend && npm test` |
| `e2e/` | Scenarios S1 to S3 in a browser against the website, the API and PostgreSQL | `cd src/frontend && npm run e2e`; see [e2e/README.md](e2e/README.md) |
| `performance/` | Page load in Chrome; response time and SQL of the API on the pilot data | By hand; see [performance/README.md](performance/README.md) |

The frontend tests import code from `src/frontend` through the `@/` alias. `frontend/tsconfig.json` lets `npm run typecheck` type-check them too.

AI grounding tests and the evaluation datasets are planned together with the AI layer; see [evaluation/README.md](../evaluation/README.md).
