# ADR-0001: Technology stack

Status: **Accepted by the team on 18 Oct 2026 and implemented** (backend, database and migrations at tag `pa2`; the AI layer is planned). **Supervisor confirmation (Altynbek Seitenov): pending**, to be recorded in [../supervisor_feedback.md](../supervisor_feedback.md).

## Context
The platform needs role-based access, a relational data model (programmes, requirements with source, status and validity dates, deadlines, applications), deterministic eligibility rules and an AI advisor that answers only from verified records. The team is two students with a short timeline.

## Options (alternatives considered)
**Backend framework:** FastAPI / Node.js (Express, NestJS) / Django
- FastAPI: typed API, automatic OpenAPI documentation, the same language as the AI and retrieval libraries.
- Node.js: one language with the frontend, but a weaker AI ecosystem.
- Django: administration and authentication built in, heavier for an API-first design.

**Database:** PostgreSQL / MongoDB / MySQL
- PostgreSQL: relational integrity, transactions, JSON support, full-text search.
- MongoDB: flexible documents, but the domain is strongly relational.
- MySQL: viable, fewer built-in search features.

**Data access:** plain SQL with psycopg 3 / an ORM (SQLAlchemy with Alembic)
- Plain SQL: every query is visible and testable, the status filter lives in the query, no extra layer to learn.
- ORM: less boilerplate, but one more abstraction and a second migration tool.

**Retrieval for the advisor:** SQL lookup of Verified records with PostgreSQL full-text search as a fallback / a vector index (pgvector, Qdrant)
- The knowledge base is small and structured, so no embeddings are needed; the non-Verified filter is part of the SQL query.

## Decision
- **Frontend:** Next.js (App Router), React, TypeScript, Tailwind CSS.
- **Backend:** FastAPI (Python), REST/JSON.
- **Database:** plain PostgreSQL 16, psycopg 3 with a thin repository layer, versioned `.sql` migrations applied by dbmate. No ORM, no pgvector.
- **AI layer (planned):** retrieval of Verified records by SQL with full-text search as fallback; an LLM API behind a provider-neutral interface; citation checks and a refusal policy.
- **Authentication (planned):** JWT with applicant and administrator roles.
- **Local environment and deployment:** Docker Compose for the backend and database; the frontend demo is deployed on Vercel.

## Rationale
- The domain is relational (programmes, requirements with source, status and validity dates, deadlines, applications), so a relational database with transactions and constraints fits better than a document store.
- One language (Python) for the backend, the matching rules and the AI layer keeps the AI and retrieval libraries close to the API.
- Plain SQL keeps every query visible and testable; the rule "only Verified records" lives in the query itself.
- The knowledge base is small and structured, so PostgreSQL full-text search is enough and avoids a second store that would have to follow every status change.

## Trade-offs
| Option | Advantage | Disadvantage |
|---|---|---|
| FastAPI (chosen) | Typed API, OpenAPI documentation, Python AI tooling | Two languages in the project (TypeScript frontend) |
| Node.js | One language with the frontend | Weaker AI tooling |
| Django | Administration and authentication built in | Heavier for an API-first design |
| PostgreSQL (chosen) | Relations, transactions, JSON, full-text search | Must be operated (Docker Compose locally) |
| MongoDB / MySQL | Flexible documents / familiar | Weak fit for strongly relational data / fewer search features |
| Plain SQL with psycopg 3 (chosen) | Visible, testable queries; one migration tool (dbmate) | Row mapping and relations written by hand |
| ORM (SQLAlchemy with Alembic) | Less boilerplate | One more abstraction and a second migration tool |
| Full-text search (chosen) | Status filter in the same query; no extra service | Weaker recall on paraphrased questions |
| Vector index (pgvector, Qdrant) | Better semantic recall | Embeddings to keep in sync with every status change; extra cost |

## Consequences
Python for the backend and the AI layer, TypeScript for the web interface, one database to operate. Relations and row mapping are written by hand. Revisit the vector index if the knowledge base outgrows full-text search (measured in evaluation direction D).

Related: [technology-comparison.md](../technology-comparison.md), [ADR-0003](ADR-0003-grounded-advisor.md), [../architecture.md](../architecture.md).
