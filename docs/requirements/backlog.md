# Product backlog

> Consistent with the PA2 report *PA2_Medeubek_Dinara_Pathly_v12.docx* (Sections 1.4, 8 and 10.1). Implementation status is the state of the repository at tag `pa2` (commit `3668e82`), not the diploma text. "Section N" in the text below refers to the PA2 report; repository files are linked.

Tasks are tracked on the YouTrack board [project DIP](https://udp.youtrack.cloud/dashboard?id=177-0). "new" in the YouTrack column means the item has no card yet (to be created when the sprint starts).

## 1. Open items, prioritised (Section 1.4)

| # | Item | Req. | Pr. | Owner | YouTrack |
|---|---|---|---|---|---|
| 1 | Pilot dataset: 20 Master’s programmes (fallback 10) offered by institutions on the Bolashak recommended list in Bolashak 2026 priority specialities (shared) | FR-04, FR-05 | M | Both | new |
| 2 | Knowledge chunk builder and Verified-only full-text retrieval | FR-10 | M | D. Medeubek | DIP-47 |
| 3 | Advisor: citation validation, refusal, fault handling | FR-10, NFR-03, NFR-09 | M | D. Medeubek | new |
| 4 | LLM client interface; onboarding extraction; test dialogues | FR-02 | M | A. Jaxygaliyev | DIP-44, 45, 46 |
| 5 | Roadmap and task endpoints; applications and checklist API | FR-09, FR-11 | M/S | A. Jaxygaliyev | DIP-41, 42 |
| 6 | Consent and account deletion; CI workflow | NFR-02, NFR-08 | M/S | D. Medeubek | new |
| 7 | Direction recommender: academic_directions data, scoring, endpoint, W5 screen | FR-13 | S | D. Medeubek | new |
| 8 | E-mail reminders | FR-12 | S | D. Medeubek | DIP-43 |

## 2. Planned tasks of D. Medeubek, Weeks 5–10 (Section 8)

Task IDs T3–T19 are those of the report; they are unrelated to the test-case IDs T1–T15 of [../evaluation.md](../evaluation.md), Section 9.5.

Status at tag `pa2`: all tasks below are **planned** (not started). Estimates and the capacity calculation: [effort-estimate.md](../project-management/effort-estimate.md); weekly plan and milestones: [sprint-plan.md](../project-management/sprint-plan.md).

| Task (YouTrack) | Owner | Week | Depends on | Priority | Status at tag pa2 |
|---|---|---|---|---|---|
| T7 Pilot dataset, own 10 programmes (new) | DM | 5 | Admin API (done) | M | Planned |
| T12 Consent and deletion; T13 CI workflow (new) | DM | 5 | — | M (T13: S) | Planned |
| T3 Chunk builder and retrieval (DIP-47) | DM | 6 | T7 | M | Planned |
| T16 Flagged record → Unknown; W2 badge fix (new) | DM | 6 | — | M | Planned (the W2 mockup part was done on 16 Dec 2026, see [../prototype/README.md](../prototype/README.md); the engine part is open) |
| T18 W5 screen into the Figma prototype (new) | DM | 6 | Fig. 11 (done) | S | Planned |
| T8 Direction B run (new) | DM | 6 | T7, T16 | M | Planned |
| T4 Advisor: citation validation, refusal, fault handling (new) | DM | 7 | T3, DIP-44 | M | Planned |
| T5 60-question set with references (new) | DM | 7 | T7 | M | Planned |
| T19 Direction A: re-check of the team member’s records (new) | DM | 7 | AJ’s 10 programmes | M | Planned |
| T10 Direction recommender FR-13 (new) | DM | 8 | T7, DIP-45 | S | Planned |
| T9 AT-13: 10 profiles and run (new) | DM | 8 | T10 | S | Planned |
| T17 E-mail reminders (DIP-43) | DM | 8 | DIP-41 | S | Planned |
| T11 Advisor and directions UI (new) | DM | 9 | T4, T10 | M (FR-13 part S) | Planned |
| T6 Direction D: Pathly vs B4, B5 (new) | DM | 9 | T4, T5 | M | Planned |
| T14 Direction E user study, SUS (new) | DM | 10 | T11, DIP-41 | M | Planned |
| T15 Report and demonstration (DIP-21) | DM | 10 | All | M | Planned |

Priority follows the requirement each task serves (FR-12, FR-13, NFR-08 are Should; the others Must). The descoping order (Section 8) drops T17 first, then the FR-13 part of T11, then reduces T9.

## 3. Dependencies on the team member (Section 8)

| Dependency (owner AJ, YouTrack) | Needed by | Used in | If late |
|---|---|---|---|
| DIP-41 Roadmap and task endpoints | Week 7 | T17 reminders, T14 user study | T17 is the first item to drop |
| DIP-44 LLM client interface | Week 6 | T4 advisor | T4 is developed against a stub of the interface |
| DIP-45, DIP-46 Onboarding extraction and test dialogues | Week 7 | T10 (controlled vocabulary of skills, interests, goals) | T10 reads the fields from the profile form |
| Pilot data, AJ’s 10 programmes | Week 6 | T19, T8 | B runs on the student’s 10 programmes (fallback) |
| Frontend connected to the backend API | Week 8 | T11 UI, T14 user study | User study runs on the API through the existing pages |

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
