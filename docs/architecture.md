# Architecture description

> Updated for PA2: Section 4 lists the eight architecture diagrams of the PA2 report and their sources. Requirement identifiers and their status are in [requirements/srs.md](requirements/srs.md); the decisions are [ADR-0001–ADR-0004](decisions/). Sections 5 and 6 are kept as written for PA1 except where noted.

This document describes the layers and components of Pathly, the role of the language model, the diagrams and how components, requirements, data and tests line up. The stack and the alternatives are in [technology-comparison.md](technology-comparison.md) and [decisions/ADR-0001-tech-stack.md](decisions/ADR-0001-tech-stack.md). Diagram sources are in [../diagrams/](../diagrams/), exports in [img/](img/).

Requirement identifiers follow the code and the proposal: objectives O1-O5 ([proposal.md](proposal.md)), FR-05 (requirements with sources and verification dates), FR-07 (data status), FR-08 (eligibility outcomes), FR-09 (roadmap), NFR-04 (explainability) and NFR-05 (validity of data).

## 1. Layers

| Layer | Technology | Responsibility |
|---|---|---|
| Presentation | Next.js (App Router), React, TypeScript, Tailwind CSS | Public pages, applicant workspace, administrator area. Shows every result with its source and verification date. |
| Application (API) | FastAPI, REST/JSON, JWT with applicant and administrator roles | Authentication and roles, endpoints, orchestration of the services below. |
| Domain logic | Python (backend), TypeScript (demo) | Data status, eligibility matching and gap analysis, roadmap generation. Deterministic. |
| AI | Provider-neutral interface to an external LLM API | Extracting a profile from conversation, explaining, answering from retrieved records. |
| Data | PostgreSQL 16 through psycopg 3, SQL migrations applied by dbmate | Programmes, requirements with source and status, deadlines, profiles, applications, tasks, audit log, conversations, knowledge chunks. |
| External | Email service, official university and scholarship websites | Reminders; the places where applicants submit and where administrators verify data. |

## 2. Components

| Component | Role |
|---|---|
| Auth and roles | Sign-in, JWT, separation of applicant and administrator actions. |
| Requirement matching and gap analysis | Compares the profile with each requirement and returns one outcome per requirement with a rule, both values and the source. |
| Roadmap generator | Turns gaps into dated tasks counted back from the verified deadline, ordered by dependencies. |
| Reminders and notifications | Scheduled jobs that send email before task dates. |
| AI service | Onboarding extraction and the advisor. Contains the retriever, the citation check and the refusal policy. |
| Retriever | Selects Verified records by SQL, with full-text search as fallback. No embeddings. |
| LLM interface | One interface for the external model, so the provider can change. |
| Administrator workflow | Verification queue, status changes, audit log. |

## 3. Role of the language model and deterministic logic
The language model helps with language: it reads the applicant's answers and proposes profile fields, explains results in plain words and answers questions from retrieved records. It does not decide anything that depends on a fact:

- **Eligibility, status and dates are computed by rules.** An outcome is Met, Not met, Pending or Unknown. A requirement whose record is not Verified on the evaluation date can only be Unknown. Only a Tier 1 source (official page or document) can make a record Verified, and a Verified record past its validity date is Stale (FR-07, FR-08, NFR-05).
- **The advisor sees only Verified records.** The retriever filters by status in the SQL query. The answer must cite the records it used; if nothing verified is found, the advisor refuses and points to the official source.
- **The applicant confirms the profile.** Extracted fields are a proposal until confirmed.
- **Roadmap dates are never invented.** If the deadline is not Verified, the first task is to verify it and the other tasks have no date (FR-09).

## 4. Diagrams

The figure numbers are those of the PA2 report (*PA2_Medeubek_Dinara_Pathly_v12.docx*, Section 3). Every export in `docs/img/` is produced from its source by [diagrams/export.sh](../diagrams/export.sh); the PNG files of Figures 2–5, 7 and 14 are pixel-identical to the images in the report; Figures 1 and 8 are the same diagrams exported at a higher resolution; in Figure 6 the footer note was corrected on 16 Dec 2026 (a flagged Verified record is not listed in the administrator queue), so it differs from the report. Superseded PA1 drafts are kept in [diagrams/archive-pa1/](../diagrams/archive-pa1/) and [img/archive-pa1/](img/archive-pa1/).

| Fig. | Diagram | Editable source | Export | What it shows |
|---|---|---|---|---|
| 1 | System context | [system-context.mmd](../diagrams/system-context.mmd) | [png](img/system-context.png), [svg](img/system-context.svg) | Pathly with the applicant, the administrator, the LLM API, e-mail and official websites |
| 2 | Use cases | [use-cases.py](../diagrams/use-cases.py) | [png](img/use-cases.png), [svg](img/use-cases.svg) | UC1–UC11 with the requirements they realise, including FR-13 |
| 3 | Components | [components.dot](../diagrams/components.dot) | [png](img/components.png), [svg](img/components.svg) | Deterministic domain logic (including the rule-based direction recommender) and the AI service |
| 4 | Deployment | [deployment.py](../diagrams/deployment.py) | [png](img/deployment.png), [svg](img/deployment.svg) | Vercel frontend, Docker Compose host (backend, jobs, migrate, PostgreSQL 16), external services; LLM and e-mail planned |
| 5 | Entity-relationship (key attributes) | [erd-key.dot](../diagrams/erd-key.dot); all attributes in [erd.mmd](../diagrams/erd.mmd) | [png](img/erd-key.png), [svg](img/erd-key.svg); full model [png](img/erd.png), [svg](img/erd.svg) | The 15 tables created by the migrations (solid) and 5 planned tables (dashed) |
| 6 | State of a requirement record | [record-status.py](../diagrams/record-status.py) (layout); [record-status.mmd](../diagrams/record-status.mmd) (transition list; checked against the code by [check_state_diagram.py](../diagrams/check_state_diagram.py)) | [png](img/record-status.png), [svg](img/record-status.svg); Mermaid version [svg](img/record-status-mermaid.svg) | The 15 transitions of `ALLOWED_TRANSITIONS` in `app/domain/verification.py`; a changed source sets a flag, not a status (the drawing is compared with the .mmd by hand, see [diagrams/README.md](../diagrams/README.md)) |
| 7 | Activity | [activity.py](../diagrams/activity.py) | [png](img/activity.png), [svg](img/activity.svg) | Target process after T16 and the chat onboarding, with swimlanes AI system, applicant, backend |
| 8 | Sequence | [sequence.mmd](../diagrams/sequence.mmd) | [png](img/sequence.png), [svg](img/sequence.svg) | Onboarding, eligibility, advisor with refusal, administrator verification |
| 14 | Ten-week plan | [gantt.py](../diagrams/gantt.py) | [png](img/gantt.png), [svg](img/gantt.svg) | Tasks T3–T19 and milestones M1–M3 |

Planned parts are marked in the diagrams themselves (dashed tables in Figure 5, "planned" in Figures 3 and 4; Figure 7 is the target process, not the state at tag `pa2`).

## 5. Alignment of components, requirements, data and tests

| Component | Requirements | Data entities | Scenario or test | Diagrams | State |
|---|---|---|---|---|---|
| Auth and roles | Roles of applicant and administrator | USERS | Sign-in as applicant or administrator in the demo; `tests/backend/test_applicant_schema.py`, `tests/backend/test_auth.py` | use-cases, components, erd | `users` table with the role in PostgreSQL; `POST /auth/register`, `POST /auth/login` and `GET /auth/me` with salted scrypt hashes and short-lived JWT in the backend (`tests/backend/test_auth.py`); `require_roles` guards (401 without a valid token, 403 for the wrong role) with `GET /admin/users` as the first administrator-only route (`tests/backend/test_access_control.py`); the frontend demo still simulates sign-in |
| Programme and requirement data | O2, FR-05, FR-07, NFR-05 | UNIVERSITIES, PROGRAMMES, REQUIREMENTS, DEADLINES, SOURCES | `tests/frontend/status.test.ts`; `tests/backend/test_universities_repository.py`, `test_migrations.py`, `test_requirements_schema.py`, `test_domain_records.py`, `test_programme_catalogue.py` | erd, components | Tables and constraints in PostgreSQL; domain status rules; public `GET /programs` (filters by level, country, field) and `GET /programs/{id}` with requirements, status, source URL and verification date; the demo is not connected to it and uses invented data |
| Matching and gap analysis | O4, FR-08, NFR-04 | APPLICANT_PROFILES, REQUIREMENTS, ELIGIBILITY_RESULTS | `tests/frontend/eligibility.test.ts`; `tests/backend/test_applicant_schema.py`, `test_eligibility_rules.py`, `test_profile_api.py`, `test_matching_operators.py`, `test_matching_engine.py`, `test_matching_catalogue.py` (catalogue T1 to T15, docs/evaluation.md 9.5), `test_eligibility_endpoint.py`, `test_eligibility_summary.py`; activity and sequence scenarios | activity, sequence, components, erd | Implemented in the demo (TypeScript); rules ported to the backend (`app/domain/eligibility.py`), recomputed into `eligibility_results` when the profile changes (`PUT /profile`); a pure matching engine with operators, GPA scale conversion and IELTS/TOEFL alternatives (`app/domain/matching/`) serves `GET /applications/{id}/eligibility` (outcome, rule, applicant value, source and verification date per requirement, summary with gaps by reason); `eligibility_results` is still filled with the older rules |
| Roadmap generator | O5, FR-09 | APPLICATIONS, ROADMAPS, ROADMAP_TASKS, ROADMAP_TASK_DEPENDENCIES | `tests/frontend/roadmap.test.ts`; `tests/backend/test_applicant_schema.py`, `test_roadmap_generator.py` | activity, sequence, components, erd | Implemented in the demo; tables in PostgreSQL; backend generator `app/domain/roadmap.py` (tasks from gaps, standard documents, topological order, deadline check), not saved or exposed by the API yet |
| Reminders | Application checklist, deadline tracking, email reminders (Should) | REMINDERS | None yet | components, erd | Settings in the demo only |
| AI onboarding | O3 | CONVERSATIONS, MESSAGES, APPLICANT_PROFILES | Onboarding scenario; evaluation in [evaluation.md](evaluation.md) | sequence, components | Scripted replies in the demo; AI layer not started |
| Retriever and advisor | AI advisor grounded in verified sources | KNOWLEDGE_CHUNKS, SOURCES, MESSAGES | Advisor scenario with refusal; evaluation in [evaluation.md](evaluation.md); `tests/backend/test_knowledge_schema.py` (ranked full-text search) | sequence, components, erd | `knowledge_chunks` with a generated tsvector and GIN index in PostgreSQL; scripted replies in the demo; AI layer not started |
| Administrator workflow | Verification of data | REQUIREMENTS, VERIFICATION_LOG | Verification scenario; `tests/backend/test_knowledge_schema.py`, `test_verification_rules.py`, `test_verification_service.py`, `test_freshness_job.py`, `test_source_archive.py`, `test_admin_queue.py`, `test_admin_catalogue.py` | sequence, use-cases, erd, record-status | Implemented in the demo (queue, audit log); backend verification service with transition rules and `verification_log`, daily job that marks expired records Stale and flags changed sources, source archive with SHA-256 snapshots that every Verified requirement points to, administrator API `GET /admin/queue`, `PATCH /admin/requirements/{id}/status` and `GET /admin/requirements/{id}/log` (`test_admin_queue.py`); catalogue CRUD for universities, sources, programmes, requirements and deadlines (`test_admin_catalogue.py`); the frontend demo is not connected to it yet |

## 6. Consistency check: open questions
The consistency pass (DIP-10) found the points below in the proposal text. The proposal belongs to Dinara Medeubek, so the text is not changed here; each point has an owner.

| Point | Finding | Status | Owner |
|---|---|---|---|
| (a) States of eligibility | O4 names three states (Meets, Action Needed, Unknown); FR-08 and section 3.3 name four (Met, Not met, Pending, Unknown). The architecture and the demo use four. | Open: align O4 | Dinara Medeubek |
| (b) Profile fields | FR-02 lists seven fields, O3 lists more (education, citizenship, document readiness). | Open: align the lists | Dinara Medeubek |
| (c) Section 9.4 | Refers to "M4 to M6", which are not defined. | Open: needs the full proposal | Dinara Medeubek |
| (d) Accuracy figure | 41.4% against 41.8% for reference [8]. | Resolved 16 Dec 2026: the published abstract of Chen et al. (2024) gives 41.4%; existing_system_comparison.md corrected | Dinara Medeubek |
| (e) pgvector and embeddings | Sections 3.5, 7.1, 7.5 mention them. The decision is plain PostgreSQL without pgvector. | Decided in ADR-0001; proposal text to update | Dinara Medeubek |
| (f) Numbering and typos | Section 7.1 appears twice; NFR-05 is truncated; "FR-0" in 7.8; "State" instead of "Stale" in Decision 4; "remainders" instead of "reminders" in FR-12. | "Stale" fixed in the technology comparison; the rest open | Dinara Medeubek |
| (g) Prototype link | The link in section 8.2 is empty. The demo is at <https://stepup.website>. | Open: add the link | Artur Jaxygaliyev |
| (h) Milestone date | "Prototype and diagram exports ready" is dated 10-20 Oct in 10.3; the exports and diagrams are in this repository now. | Open: update the date | Dinara Medeubek |

Names, identifiers and scope used here (roles, 20 pilot programmes, the stack) match the README and the other documents in this folder.
