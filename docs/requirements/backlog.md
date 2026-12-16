# Product backlog

> Updated on 16 Dec 2026 from the YouTrack board; plan numbering Week 1 (completed) to Week 10. Section 4 is consistent with the PA2 report *PA2_Medeubek_Dinara_Pathly_v12.docx* (Section 10.1); Sections 1–3 replace its Sections 1.4 and 8 (see [../project-management/sprint-plan.md](../project-management/sprint-plan.md), Section 5). Implementation status is the state of the repository at tag `pa2` (commit `3668e82`), not the diploma text. "Section N" in the text below refers to the PA2 report; repository files are linked.

Tasks are tracked on the YouTrack board [project DIP](https://udp.youtrack.cloud/dashboard?id=177-0). "new" in the YouTrack column means the item has no card yet (to be created when the sprint starts).

## 1. YouTrack backlog of the remaining work (DIP-20, DIP-21, DIP-41–DIP-98)

Read from the YouTrack board on 16 Dec 2026 (screenshots of the board): card, title (shortened where long), assignee and column. The cards have no priority, estimate or state set ("Нет: priority", "Нет: состояние"); the requirement column and the plan column are added here. Cards DIP-1–DIP-40 are completed (Week 1; merged pull requests in Section 4). Hours and weeks: [../project-management/effort-estimate.md](../project-management/effort-estimate.md) and [../project-management/sprint-plan.md](../project-management/sprint-plan.md).

| Card | Title | Assignee | Column | Requirement | Plan (Weeks 2–10) |
|---|---|---|---|---|---|
| DIP-20 | Artur's demonstration: trace a task to its deliverable | Artur | Разработка (in development) | — | Committed, Week 10 |
| DIP-21 | Dinara's demonstration: trace a task to its deliverable | Dinara | Разработка (in development) | — | Committed, Week 10 |
| DIP-41 | Roadmap and task endpoints with recomputation | Dinara | Очередь (queue) | FR-09 | Committed, Week 2 |
| DIP-42 | Applications, shortlist and checklist API | Artur | Очередь (queue) | FR-11 | Outside the plan (Should) |
| DIP-43 | E-mail reminders for deadlines and tasks | Dinara | Очередь (queue) | FR-12 | Outside the plan (Should) |
| DIP-44 | Provider-neutral LLM client interface | Artur | Очередь (queue) | FR-02, FR-10 | Committed, Week 2 |
| DIP-45 | Onboarding profile extraction with schema validation and follow-up questions | Artur | Очередь (queue) | FR-02 | Committed, Week 2 |
| DIP-46 | Onboarding test dialogues and extraction accuracy | Artur | Очередь (queue) | FR-02 (AT-02) | Committed, Week 3 |
| DIP-47 | Knowledge chunk builder and verified-only full-text retrieval | Dinara | Очередь (queue) | FR-10, NFR-03 | Committed, Week 3 |
| DIP-48 | Advisor answer generation with mandatory citations | Dinara | Очередь (queue) | FR-10 | Committed, Week 4 |
| DIP-49 | Citation validation and refusal policy | Dinara | Очередь (queue) | FR-10, NFR-03 | Committed, Week 4 |
| DIP-50 | Advisor endpoint and chat history storage | Artur | Очередь (queue) | FR-10 | Committed, Week 5 |
| DIP-51 | Uniform error handling, structured logging, CORS, rate limiting | Dinara | Очередь (queue) | NFR-01, NFR-09 | Committed, Week 2 |
| DIP-52 | Account and data deletion | Artur | Очередь (queue) | NFR-02 | Committed, Week 3 |
| DIP-53 | Select pilot programmes and define the programme template | Dinara | Очередь (queue) | FR-04, FR-05 | Committed, Week 2 |
| DIP-54 | Enter requirements and deadlines from official sources with snapshots | Dinara | Очередь (queue) | FR-05 | Committed, Week 3 |
| DIP-55 | Verify the pilot dataset by a second team member | Artur | Очередь (queue) | FR-05 (direction A) | Committed, Week 4 |
| DIP-56 | Seed script and dataset documentation | Dinara | Очередь (queue) | FR-05 | Committed, Week 5 |
| DIP-57 | Dataset edge cases for evaluation | Artur | Очередь (queue) | FR-08 (direction B) | Committed, Week 4 |
| DIP-58 | Typed API client and authentication in the frontend | Artur | Очередь (queue) | FR-01 | Committed, Week 4 |
| DIP-59 | Connect onboarding chat and profile pages to the API | Artur | Очередь (queue) | FR-02, FR-03 | Committed, Week 5 |
| DIP-60 | Connect programme catalogue and programme page to the API | Dinara | Очередь (queue) | FR-04 | Committed, Week 6 |
| DIP-61 | Eligibility view with outcomes and explanations | Dinara | Очередь (queue) | FR-08, NFR-04 | Committed, Week 5 |
| DIP-62 | Connect roadmap page and task status updates | Dinara | Очередь (queue) | FR-09 | Committed, Week 6 |
| DIP-63 | Connect AI advisor chat with citations and refusal display | Artur | Очередь (queue) | FR-10 | Committed, Week 6 |
| DIP-64 | Connect administrator panel for verification queues and data management | Artur | Очередь (queue) | FR-06 | Committed, Week 6 |
| DIP-65 | Connect application tracker, checklist and notification settings | Dinara | Очередь (queue) | FR-11, FR-12 | Outside the plan (Should) |
| DIP-66 | Loading, empty and error states, responsive layout, accessibility | Dinara | Очередь (queue) | NFR-07 | Stretch (Week 7 if time allows) |
| DIP-67 | English and Russian interface text, Kazakh | Artur | Очередь (queue) | NAT-07 | Stretch (Week 6 if time allows) |
| DIP-68 | Remove demonstration data and add a data provenance notice | Dinara | Очередь (queue) | FR-05 | Stretch (Week 5 if time allows) |
| DIP-69 | CI pipeline for backend and frontend | Artur | Очередь (queue) | NFR-08 | Committed, Week 3 |
| DIP-70 | Integration tests for all API endpoints | Dinara | Очередь (queue) | NFR-08 | Committed, Week 7 |
| DIP-71 | End-to-end tests for scenarios S1–S3 | Artur | Очередь (queue) | FR-01–FR-10 | Committed, Week 7 |
| DIP-72 | Security review: roles, tokens, input validation, secrets, dependencies | Dinara | Очередь (queue) | NFR-01 | Committed, Week 7 |
| DIP-73 | Performance tests and tuning of slow queries | Artur | Очередь (queue) | NFR-06 | Outside the plan (Should) |
| DIP-74 | Reliability tests with fault injection | Dinara | Очередь (queue) | NFR-09 | Outside the plan (Should) |
| DIP-75 | Prepare and run usability sessions with SUS | Artur | Очередь (queue) | NFR-07 (direction E) | Committed, Week 7 |
| DIP-76 | Fix defects found in testing and usability sessions | Dinara | Очередь (queue) | — | Committed, Week 9 |
| DIP-77 | Deploy the backend and database to a production environment | Artur | Очередь (queue) | NAT-02 | Committed, Week 9 |
| DIP-78 | Database backups, health monitoring and logs | Dinara | Очередь (queue) | NFR-09 | Outside the plan (Should) |
| DIP-79 | Verify a clean-clone installation from the README | Dinara | Очередь (queue) | — | Committed, Week 10 |
| DIP-80 | Release candidate and release tag | Artur | Очередь (queue) | — | Committed, Week 10 |
| DIP-81 | Full README with the required sections | Dinara | Очередь (queue) | — | Committed, Week 6 |
| DIP-82 | Update ADR-0001 and architecture documentation | Artur | Очередь (queue) | — | Stretch (Week 9 if time allows) |
| DIP-83 | Export final diagrams into the repository | Artur | Очередь (queue) | — | Stretch (Week 9 if time allows) |
| DIP-84 | Dependency and licence list | Dinara | Очередь (queue) | — | Stretch (Week 9 if time allows) |
| DIP-85 | Test materials folder and test report | Dinara | Очередь (queue) | NFR-08 | Committed, Week 10 |
| DIP-86 | Update docs/evidence.md and the requirement change log | Artur | Очередь (queue) | — | Committed, Week 5 |
| DIP-87 | Contribution log and supervisor meeting notes (kept weekly; final update) | Dinara | Очередь (queue) | — | Committed, Week 10 |
| DIP-88 | Architecture and user guide for the final delivery | Artur | Очередь (queue) | — | Committed, Week 10 |
| DIP-89 | Reference labels for the eligibility evaluation (direction B) | Dinara | Очередь (queue) | FR-08 | Committed, Week 5 |
| DIP-90 | Eligibility and gap analysis evaluation with baselines (direction B) | Artur | Очередь (queue) | FR-08 | Committed, Week 8 |
| DIP-91 | Roadmap evaluation (direction C) | Dinara | Очередь (queue) | FR-09 | Committed, Week 8 |
| DIP-92 | Advisor test set and three configurations (direction D) | Artur | Очередь (queue) | FR-10, NFR-03 | Committed, Week 8 |
| DIP-93 | Comparison with manual planning (direction E) | Dinara | Очередь (queue) | RQ2 | Committed, Week 8 |
| DIP-94 | Analyse results, tables and figures vs success criteria | Artur | Очередь (queue) | — | Committed, Week 9 |
| DIP-95 | Verify every reference: DOI, bibliographic details, search protocol dates | Dinara | Очередь (queue) | — | Committed, Week 8 |
| DIP-96 | Re-check the comparison of existing platforms on official sites | Artur | Очередь (queue) | — | Stretch (Week 9 if time allows) |
| DIP-97 | Update the thesis text with implementation facts and evaluation results | Dinara | Очередь (queue) | — | Committed, Week 9 |
| DIP-98 | Individual contribution statements for each author | Artur | Очередь (queue) | — | Committed, Week 10 |

**Work without a card** (cards to create; IDs are not invented here):

| Item | Requirement | Owner (PA2) | Plan |
|---|---|---|---|
| T16 Flagged record → Unknown in matching, property test extended | FR-08 (Must) | D. Medeubek | Committed, Week 5 (3.2 h) |
| Consent screen before onboarding (NAT-01, NFR-02); DIP-52 covers deletion only | NFR-02 (Must) | — | Not scheduled: needs a card and an owner |
| FR-13 recommender, AT-13 run, W5 screen in Figma, directions UI (PA2 T9, T10, T18, part of T11) | FR-13 (Should) | — | Later stage (after the MVP) |

## 2. Prioritisation

Priority follows the requirement each card serves: Must cards (FR-01–FR-10, NFR-01–NFR-05) and the evaluation and delivery cards are committed; Should cards (FR-11, FR-12, FR-13, NFR-06, NFR-09 tests) are outside the plan; polish and largely done items are stretch. Reasons per card: [effort-estimate.md](../project-management/effort-estimate.md), Section 5. Dependencies between the cards: [sprint-plan.md](../project-management/sprint-plan.md), Section 2.

Task IDs T3–T19 of the PA2 report map to these cards as listed in [effort-estimate.md](../project-management/effort-estimate.md), Section 6; they are unrelated to the test-case IDs T1–T15 of [../evaluation.md](../evaluation.md), Section 9.5.

## 3. Owners that differ from the PA2 report

The board assigns some work differently from PA2 report v12 (Section 8). The board is followed: DIP-41 roadmap endpoints (Dinara; report: AJ), DIP-52 account deletion (Artur; report T12: DM), DIP-69 CI (Artur; report T13: DM), DIP-55 dataset re-check (Artur; report T19: DM), DIP-90 direction B run (Artur; report T8: DM), DIP-92 direction D (Artur; report T5, T6: DM), DIP-75 usability sessions (Artur; report T14: DM), DIP-91 direction C (Dinara; report: AJ), DIP-63 advisor chat UI (Artur; report T11: DM).

## 4. Completed backlog items (Section 10.1)

Pull requests authored by D. Medeubek and merged into `main`. Numbers, merge commits and commit hashes were re-checked with `git log` on 16 Dec 2026 (see [../evidence.md](../evidence.md), Section "Verification log").

| PR | YouTrack | Content | Merged | Commit |
|---|---|---|---|---|
| #16 | DIP-1 | Project proposal and scope | 24 Oct | 9ff73e0 |
| #17 | DIP-4 | Evidence log and requirement change log | 24 Oct | 8803f2c |
| #12 | DIP-2 | Interview records E3, E4 | 24 Oct | 19f69d5 |
| #11 | DIP-5 | Literature review | 24 Oct | 2225ae5 |
| #10 | DIP-6 | Comparison of existing systems | 24 Oct | f66f1f2 |
| #13 | DIP-12 | Verification and evaluation plan | 24 Oct | b6e1f2a |
| #14 | DIP-13 | Project management and risks | 24 Oct | 63b635b |
| #15 | DIP-17 | Supervisor feedback log | 24 Oct | 0307657 |
| #18 | DIP-18 | Contribution log | 24 Oct | 8b65613 |
| #28 | DIP-27 | Register, login, JWT | 8 Dec | 641fdfe |
| #29 | DIP-28 | Role-based access control | 8 Dec | d3e29ad |
| #30 | DIP-29 | Requirement and deadline domain models | 8 Dec | 1dddc78, ae49414 |
| #34 | DIP-33 | Admin verification queue API | 8 Dec | d8edd06 |
| #35 | DIP-34 | Admin catalogue CRUD | 8 Dec | 5510a42 |
| #36 | DIP-35 | Programme catalogue API | 8 Dec | 2cee7da |
| #38 | DIP-37 | Matching engine core | 9 Dec | b3f53d4 |
| #40 | DIP-39 | Eligibility endpoint and gap summary | 10 Dec | 957baa8 |

PR #17 belongs to task DIP-4: its branch (`DIP-4-evidence-log`) and its title (merge commit `8eede35`: "DIP-4 Add evidence and requirement change log") use DIP-4; only the message of its commit `8803f2c` says "DIP-3", a typo ([../CONTRIBUTION_LOG.md](../CONTRIBUTION_LOG.md), Section 3).
