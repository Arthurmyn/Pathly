# Architecture description

This document describes the layers and components of Pathly, the role of the language model, the six diagrams and how components, requirements, data and tests line up. The stack and the alternatives are in [technology-comparison.md](technology-comparison.md) and [decisions/ADR-0001-tech-stack.md](decisions/ADR-0001-tech-stack.md). Diagram sources are in [../diagrams/](../diagrams/), exports in [img/](img/).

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

| Diagram | Source | Export | What it shows |
|---|---|---|---|
| System context | [system-context.mmd](../diagrams/system-context.mmd) | [svg](img/system-context.svg), [png](img/system-context.png) | Pathly with its users and external systems. |
| Use cases | [use-cases.mmd](../diagrams/use-cases.mmd) | [svg](img/use-cases.svg), [png](img/use-cases.png) | What applicants and administrators can do. |
| Components | [components.mmd](../diagrams/components.mmd) | [svg](img/components.svg), [png](img/components.png) | Components of section 2 and how they call each other. |
| Entity-relationship | [erd.mmd](../diagrams/erd.mmd) | [svg](img/erd.svg), [png](img/erd.png) | Planned data model. Requirements and deadlines carry source, status, verification date and validity date; knowledge chunks are plain text. |
| Activity | [activity.mmd](../diagrams/activity.mmd) | [svg](img/activity.svg), [png](img/activity.png) | From registration to a personalised roadmap, including Unknown outcomes and undated tasks. |
| Sequence | [sequence.mmd](../diagrams/sequence.mmd) | [svg](img/sequence.svg), [png](img/sequence.png) | Onboarding, eligibility analysis, advisor with refusal, administrator verification. |
| State | [record-status.mmd](../diagrams/record-status.mmd) | [svg](img/record-status.svg), [png](img/record-status.png) | Allowed status transitions of a record; only a Tier 1 source leads to Verified. |

## 5. Alignment of components, requirements, data and tests

| Component | Requirements | Data entities | Scenario or test | Diagrams | State |
|---|---|---|---|---|---|
| Auth and roles | Roles of applicant and administrator | USERS | Sign-in as applicant or administrator in the demo; `tests/backend/test_applicant_schema.py`, `tests/backend/test_auth.py` | use-cases, components, erd | `users` table with the role in PostgreSQL; `POST /auth/register`, `POST /auth/login` and `GET /auth/me` with salted scrypt hashes and short-lived JWT in the backend (`tests/backend/test_auth.py`); `require_roles` guards (401 without a valid token, 403 for the wrong role) with `GET /admin/users` as the first administrator-only route (`tests/backend/test_access_control.py`); `DELETE /auth/me` deletes the applicant's account and all of its data, confirmed by password (`app/services/accounts.py`, `tests/backend/test_account_deletion.py`, DIP-52); the frontend signs up, logs in and guards `/app` and `/admin` by the role from the API through a client typed from the OpenAPI schema (`src/frontend/lib/api/`, `lib/auth/`, `tests/frontend/api-client.test.ts`, `auth.test.ts`, DIP-58); account deletion is not connected in the frontend yet |
| Programme and requirement data | O2, FR-05, FR-07, NFR-05 | UNIVERSITIES, PROGRAMMES, REQUIREMENTS, DEADLINES, SOURCES | `tests/frontend/status.test.ts`; `tests/backend/test_universities_repository.py`, `test_migrations.py`, `test_requirements_schema.py`, `test_domain_records.py`, `test_programme_catalogue.py` | erd, components | Tables and constraints in PostgreSQL; domain status rules; public `GET /programs` (filters by level, country, field) and `GET /programs/{id}` with requirements, status, source URL and verification date; the demo is not connected to it and uses invented data |
| Matching and gap analysis | O4, FR-08, NFR-04 | APPLICANT_PROFILES, REQUIREMENTS, ELIGIBILITY_RESULTS | `tests/frontend/eligibility.test.ts`; `tests/backend/test_applicant_schema.py`, `test_eligibility_rules.py`, `test_profile_api.py`, `test_matching_operators.py`, `test_matching_engine.py`, `test_matching_catalogue.py` (catalogue T1 to T15, docs/evaluation.md 9.5), `test_eligibility_endpoint.py`, `test_eligibility_summary.py`; activity and sequence scenarios | activity, sequence, components, erd | Implemented in the demo (TypeScript); rules ported to the backend (`app/domain/eligibility.py`), recomputed into `eligibility_results` when the profile changes (`PUT /profile`); a pure matching engine with operators, GPA scale conversion and IELTS/TOEFL alternatives (`app/domain/matching/`) serves `GET /applications/{id}/eligibility` (outcome, rule, applicant value, source and verification date per requirement, summary with gaps by reason); `eligibility_results` is still filled with the older rules |
| Roadmap generator | O5, FR-09 | APPLICATIONS, ROADMAPS, ROADMAP_TASKS, ROADMAP_TASK_DEPENDENCIES | `tests/frontend/roadmap.test.ts`; `tests/backend/test_applicant_schema.py`, `test_roadmap_generator.py` | activity, sequence, components, erd | Implemented in the demo; tables in PostgreSQL; backend generator `app/domain/roadmap.py` (tasks from gaps, standard documents, topological order, deadline check), saved as versions and exposed by `GET /applications/{id}/roadmap` and `PATCH /roadmap/tasks/{id}`, recomputed when the profile, a task or a requirement status changes (DIP-41) |
| Applications and checklist | O5, application checklist | APPLICATIONS, APPLICATION_CHECKLIST_TICKS, REQUIREMENTS | `tests/backend/test_applications_api.py`, `test_application_rules.py`, `test_applicant_schema.py`, `test_migrations.py` | components, erd | Backend: shortlist (`POST`/`GET /applications`), status changes with fixed transitions (`PATCH /applications/{id}`), removal, and a checklist built from the programme's requirements and the standard documents with stored ticks (`GET /applications/{id}/checklist`, `PUT /applications/{id}/checklist/{key}`) (DIP-42); the demo keeps its own shortlist and is not connected yet |
| Reminders | Application checklist, deadline tracking, email reminders (Should) | REMINDERS | `tests/backend/test_reminder_rules.py`, `test_reminder_job.py` | components, erd | Backend: daily job `app.jobs.reminders` sends e-mail through the `EmailSender` interface before verified deadlines and task dates (DIP-43); settings in the demo only; applicants set their own on/off switch and intervals with `GET`/`PUT /reminder-settings` (table `reminder_settings`, DIP-65), which the daily job uses instead of its default intervals (`tests/backend/test_reminder_settings.py`) |
| LLM interface | Provider-neutral interface; risk "LLM cost, service outage, or model changes" ([project_management.md](project_management.md)) | none (calls are logged with model name and version) | `tests/backend/test_llm_client.py`, `test_llm_anthropic.py` | components | `app/llm/`: `LLMClient` with one provider (Claude API through the official SDK) and a fake for tests; configurable model, version label, timeout, retries; controlled errors; a record of every call with the model that served it (DIP-44); not used by an endpoint yet |
| AI onboarding | O3 | ONBOARDING_DRAFTS, ONBOARDING_EXTRACTIONS, APPLICANT_PROFILES | Onboarding scenario; evaluation in [evaluation.md](evaluation.md); `tests/backend/test_onboarding_rules.py`, `test_onboarding_api.py` | sequence, components, erd | Backend extraction (DIP-45): redacted text to the LLM client, every value validated like `PUT /profile`, fixed follow-up questions for missing required fields, a draft the applicant confirms; only the confirmed profile reaches matching. The frontend runs scenario S1 on these endpoints (DIP-59): AI notice before the first message, proposal shown for editing and confirmation, manual entry when the model fails; the profile page loads and saves `GET`/`PUT /profile` (`src/frontend/components/onboarding-chat.tsx`, `lib/onboarding.ts`, `lib/profile-api.ts`, `tests/frontend/onboarding.test.ts`, `profile-api.test.ts`); no automated browser test of S1 yet (DIP-71) |
| Retriever and advisor | AI advisor grounded in verified sources | KNOWLEDGE_CHUNKS, SOURCES, MESSAGES | Advisor scenario with refusal; evaluation in [evaluation.md](evaluation.md); `tests/backend/test_knowledge_schema.py` (ranked full-text search) | sequence, components, erd | `knowledge_chunks` with a generated tsvector and GIN index in PostgreSQL; chunk builder and verified-only retrieval `app/services/knowledge.py`, `tests/backend/test_knowledge_builder.py` (DIP-47); `POST /advisor/ask` answers from the retrieved chunks and refuses unless it cites them, with sources and verification dates, `tests/backend/test_advisor.py` (DIP-48); refusal policy and citation/figure validation `app/domain/guardrails.py`, `tests/backend/test_guardrails.py`, `test_advisor_refusals.py` (DIP-49); chat history in CONVERSATIONS and MESSAGES with list and delete endpoints, deleted with the account, `app/services/chat_history.py`, `tests/backend/test_advisor_history.py` (DIP-50); advisor chat on the API with numbered citations, refusal reasons and a verification request, `src/frontend/components/advisor-chat.tsx`, `src/frontend/lib/advisor.ts`, `tests/frontend/advisor.test.ts` (DIP-63) |
| Administrator workflow | Verification of data | REQUIREMENTS, VERIFICATION_LOG | Verification scenario; `tests/backend/test_knowledge_schema.py`, `test_verification_rules.py`, `test_verification_service.py`, `test_freshness_job.py`, `test_source_archive.py`, `test_admin_queue.py`, `test_admin_catalogue.py` | sequence, use-cases, erd, record-status | Backend verification service with transition rules and `verification_log`, daily job that marks expired records Stale and flags changed sources, source archive with SHA-256 snapshots that every Verified requirement points to, administrator API `GET /admin/queue`, `PATCH /admin/requirements/{id}/status` and `GET /admin/requirements/{id}/log` (`test_admin_queue.py`); catalogue CRUD for universities, sources, programmes, requirements and deadlines (`test_admin_catalogue.py`); administrator panel on the API: queues, status change with source and note, per-record log, programme and requirement forms, `src/frontend/components/admin-*.tsx`, `requirement-editor.tsx`, `lib/admin-api.ts`, `tests/frontend/admin-api.test.ts` (DIP-64) |

## 6. Consistency check: open questions
The consistency pass (DIP-10) found the points below in the proposal text. The proposal belongs to Dinara Medeubek, so the text is not changed here; each point has an owner.

| Point | Finding | Status | Owner |
|---|---|---|---|
| (a) States of eligibility | O4 names three states (Meets, Action Needed, Unknown); FR-08 and section 3.3 name four (Met, Not met, Pending, Unknown). The architecture and the demo use four. | Open: align O4 | Dinara Medeubek |
| (b) Profile fields | FR-02 lists seven fields, O3 lists more (education, citizenship, document readiness). | Open: align the lists | Dinara Medeubek |
| (c) Section 9.4 | Refers to "M4 to M6", which are not defined. | Open: needs the full proposal | Dinara Medeubek |
| (d) Accuracy figure | 41.4% against 41.8% for reference [8]. | Open: check the source | Dinara Medeubek |
| (e) pgvector and embeddings | Sections 3.5, 7.1, 7.5 mention them. The decision is plain PostgreSQL without pgvector. | Decided in ADR-0001; proposal text to update | Dinara Medeubek |
| (f) Numbering and typos | Section 7.1 appears twice; NFR-05 is truncated; "FR-0" in 7.8; "State" instead of "Stale" in Decision 4; "remainders" instead of "reminders" in FR-12. | "Stale" fixed in the technology comparison; the rest open | Dinara Medeubek |
| (g) Prototype link | The link in section 8.2 is empty. The demo is at <https://stepup.website>. | Open: add the link | Artur Jaxygaliyev |
| (h) Milestone date | "Prototype and diagram exports ready" is dated 10-20 Oct in 10.3; the exports and diagrams are in this repository now. | Open: update the date | Dinara Medeubek |

Names, identifiers and scope used here (roles, 20 pilot programmes, the stack) match the README and the other documents in this folder.
