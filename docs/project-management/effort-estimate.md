# Effort estimate

> Updated on 16 Dec 2026 from the YouTrack board (cards DIP-41–DIP-98, read from screenshots of the board: titles and assignees; the cards carry no estimate, priority or state yet). **Week numbering changed:** all work up to tag `pa2` (PA1, PA2, pull requests #10–#41) is now **Week 1 (completed)**, and the remaining plan covers **Weeks 2–10**. PA2 report v12 (Section 8) still uses the earlier numbering, in which this work was Weeks 1–4 and the plan covered Weeks 5–10; the report sections to change are listed in [sprint-plan.md](sprint-plan.md), Section 5.

## 1. Capacity

| Item | Dinara Medeubek | Arthur Jaxygaliyev | Team |
|---|---|---|---|
| Course load per student (10 weeks × 15 h) | 150 h | 150 h | 300 h |
| Week 1, completed (counted at the norm of 15 h; hours were not logged) | 15 h | 15 h | 30 h |
| Weeks 2–10 (9 × 15 h) | 135 h | 135 h | 270 h |
| Fixed overhead 0.5 h per week (reviews of the other member's pull requests, board update, progress note) | 4.5 h | 4.5 h | 9 h |
| **Task capacity, Weeks 2–10** | **130.5 h** | **130.5 h** | **261.0 h** |
| Committed tasks (Section 3) | 129.4 h | 128.4 h | 257.8 h |
| **Buffer** | **1.1 h** | **2.1 h** | **3.2 h** |

Arthur Jaxygaliyev's capacity is assumed equal to the course norm; he is in another instructor group, and his weekly hours are to be confirmed by him.

## 2. How the hours were estimated

Three-point estimates in hours, E = (O + 4M + P) / 6, each including tests and the pull request. The YouTrack cards carry no estimate yet, so no hour figure was taken from YouTrack. Two sources are used, and the "Basis" column names which one applies to each card:

- **PA2 estimate** — the card does the same work as a task estimated in PA2 report v12 (Section 8); its O, M and P are kept unchanged. The mapping is in Section 6.
- **Size class** — the card has no earlier estimate. It is given the O/M/P of a PA2 task of comparable size: **S** = 2 / 3 / 5 h (E 3.2 h, as T16), **M** = 3 / 5 / 8 h (E 5.2 h, as T3 and T17), **L** = 5 / 8 / 13 h (E 8.3 h, as T4). These are proposals: each owner confirms or corrects the estimate on the card when the sprint starts, and the totals are recomputed.

Actual hours are logged on the YouTrack cards from Week 2 and compared with E at each sprint end. [check_plan.py](check_plan.py) recomputes every E, the totals, the weekly loads and the buffer from the tables in this file.

## 3. Committed tasks, Weeks 2–10

DM = D. Medeubek, AJ = A. Jaxygaliyev (YouTrack assignees, unchanged). T16 has no YouTrack card yet; a card must be created (it is a Must item of FR-08).

| Task (YouTrack) | Owner | Wk | O | M | P | E | Basis of the estimate | Depends on |
|---|---|---|---|---|---|---|---|---|
| DIP-41 Roadmap and task endpoints with recomputation | DM | 2 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-40 (done) |
| DIP-51 Uniform error handling, structured logging, CORS, rate limiting | DM | 2 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | — |
| DIP-53 Select pilot programmes and define the programme template | DM | 2 | 2 | 3 | 5 | 3.2 | size S (as T16) | — |
| DIP-44 Provider-neutral LLM client interface | AJ | 2 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | — |
| DIP-45 Onboarding profile extraction with schema validation and follow-up questions | AJ | 2 | 5 | 8 | 13 | 8.3 | size L (as T4) | DIP-44 |
| DIP-47 Knowledge chunk builder and verified-only full-text retrieval | DM | 3 | 3 | 5 | 8 | 5.2 | PA2 estimate T3 | DIP-54 |
| DIP-54 Enter requirements and deadlines from official sources with snapshots | DM | 3 | 6 | 9 | 14 | 9.3 | PA2 estimate T7 | DIP-53 |
| DIP-46 Onboarding test dialogues and extraction accuracy | AJ | 3 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-45 |
| DIP-52 Account and data deletion | AJ | 3 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | — |
| DIP-69 CI pipeline for backend and frontend | AJ | 3 | 2 | 3 | 5 | 3.2 | size S (as T16) | — |
| DIP-48 Advisor answer generation with mandatory citations | DM | 4 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-44, DIP-47 |
| DIP-49 Citation validation and refusal policy | DM | 4 | 5 | 8 | 13 | 8.3 | PA2 estimate T4 | DIP-48 |
| DIP-55 Verify the pilot dataset by a second team member | AJ | 4 | 2 | 3 | 5 | 3.2 | size S (as T16) | DIP-54 |
| DIP-57 Dataset edge cases for evaluation | AJ | 4 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-54 |
| DIP-58 Typed API client and authentication in the frontend | AJ | 4 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | — |
| DIP-56 Seed script and dataset documentation | DM | 5 | 2 | 3 | 5 | 3.2 | size S (as T16) | DIP-54 |
| DIP-61 Eligibility view with outcomes and explanations | DM | 5 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-58 |
| DIP-89 Reference labels for the eligibility evaluation (direction B) | DM | 5 | 2 | 3 | 5 | 3.2 | size S (as T16) | DIP-57 |
| T16 Flagged record → Unknown in matching (no YouTrack card yet) | DM | 5 | 2 | 3 | 5 | 3.2 | PA2 estimate T16 | — |
| DIP-50 Advisor endpoint and chat history storage | AJ | 5 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-48 |
| DIP-59 Connect onboarding chat and profile pages to the API | AJ | 5 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-45, DIP-58 |
| DIP-86 Update docs/evidence.md and the requirement change log | AJ | 5 | 2 | 3 | 5 | 3.2 | size S (as T16) | — |
| DIP-60 Connect programme catalogue and programme page to the API | DM | 6 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-58, DIP-56 |
| DIP-62 Connect roadmap page and task status updates | DM | 6 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-41, DIP-58 |
| DIP-81 Full README with the required sections | DM | 6 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | — |
| DIP-63 Connect AI advisor chat with citations and refusal display | AJ | 6 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-50, DIP-58 |
| DIP-64 Connect administrator panel for verification queues and data management | AJ | 6 | 5 | 8 | 13 | 8.3 | size L (as T4) | DIP-58 |
| DIP-70 Integration tests for all API endpoints | DM | 7 | 5 | 8 | 13 | 8.3 | size L (as T4) | DIP-41, DIP-42, DIP-50 |
| DIP-72 Security review: roles, tokens, input validation, secrets, dependencies | DM | 7 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-51 |
| DIP-71 End-to-end tests for scenarios S1–S3 | AJ | 7 | 5 | 8 | 13 | 8.3 | size L (as T4) | DIP-59–DIP-63 |
| DIP-75 Prepare and run usability sessions with SUS | AJ | 7 | 5 | 8 | 13 | 8.3 | size L (as T4) | DIP-66 |
| DIP-91 Roadmap evaluation (direction C) | DM | 8 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-41, DIP-54 |
| DIP-93 Comparison with manual planning (direction E) | DM | 8 | 5 | 7 | 10 | 7.2 | PA2 estimate T14 | DIP-75 |
| DIP-95 Verify every reference: DOI, bibliographic details, search protocol dates | DM | 8 | 2 | 3 | 5 | 3.2 | size S (as T16) | — |
| DIP-90 Eligibility and gap analysis evaluation with baselines (direction B) | AJ | 8 | 3 | 4 | 6 | 4.2 | PA2 estimate T8 | DIP-89, T16 |
| DIP-92 Advisor test set and three configurations (direction D) | AJ | 8 | 7 | 11 | 18 | 11.5 | PA2 estimates T5 + T6 | DIP-49, DIP-50 |
| DIP-76 Fix defects found in testing and usability sessions | DM | 9 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-70–DIP-75 |
| DIP-97 Update the thesis text with implementation facts and evaluation results | DM | 9 | 5 | 8 | 13 | 8.3 | size L (as T4) | DIP-94 |
| DIP-77 Deploy the backend and database to a production environment | AJ | 9 | 5 | 8 | 13 | 8.3 | size L (as T4) | DIP-69 |
| DIP-94 Analyse results, tables and figures vs success criteria | AJ | 9 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-90–DIP-93 |
| DIP-21 Dinara's demonstration: trace a task to its deliverable | DM | 10 | 2 | 3 | 5 | 3.2 | size S (as T16) | DIP-80 |
| DIP-79 Verify a clean-clone installation from the README | DM | 10 | 2 | 3 | 5 | 3.2 | size S (as T16) | DIP-81 |
| DIP-85 Test materials folder and test report | DM | 10 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-70–DIP-76 |
| DIP-87 Contribution log and supervisor meeting notes (kept weekly; final update) | DM | 10 | 2 | 3 | 5 | 3.2 | size S (as T16) | — |
| DIP-20 Artur's demonstration: trace a task to its deliverable | AJ | 10 | 2 | 3 | 5 | 3.2 | size S (as T16) | DIP-80 |
| DIP-80 Release candidate and release tag | AJ | 10 | 2 | 3 | 5 | 3.2 | size S (as T16) | DIP-76, DIP-77 |
| DIP-88 Architecture and user guide for the final delivery | AJ | 10 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-80 |
| DIP-98 Individual contribution statements for each author | AJ | 10 | 2 | 3 | 5 | 3.2 | size S (as T16) | DIP-87 |
| Total committed | | | | | | 257.8 | DM 129.4 h, AJ 128.4 h | |

## 4. Weekly load (committed tasks)

| Week | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | Total |
|---|---|---|---|---|---|---|---|---|---|---|
| D. Medeubek | 13.6 | 14.5 | 13.5 | 14.8 | 15.6 | 13.5 | 15.6 | 13.5 | 14.8 | 129.4 |
| A. Jaxygaliyev | 13.5 | 13.6 | 13.6 | 13.6 | 13.5 | 16.6 | 15.7 | 13.5 | 14.8 | 128.4 |
| Team | 27.1 | 28.1 | 27.1 | 28.4 | 29.1 | 30.1 | 31.3 | 27.0 | 29.6 | 257.8 |

The norm is 14.5 h of task time per week. Tasks are not split across weeks, so single weeks deviate: no week exceeds 15.6 h for D. Medeubek; for A. Jaxygaliyev Weeks 7 and 8 are 16.6 h and 15.7 h because the end-to-end tests, the usability sessions and two evaluation runs depend on the integrated interface (Week 6) and must finish before the results are analysed in Week 9. This overload is risk R13 in the [risk register](risk-register.md).

## 5. Tasks not in the committed plan

**Stretch** — scheduled only if the buffer allows, in the week shown; they are the first candidates when there is spare time.

| Task (YouTrack) | Owner | Wk | O | M | P | E | Basis of the estimate | Depends on |
|---|---|---|---|---|---|---|---|---|
| DIP-68 Remove demonstration data and add a data provenance notice | DM | 5 | 2 | 3 | 5 | 3.2 | size S (as T16) | DIP-56 |
| DIP-67 English and Russian interface text, Kazakh | AJ | 6 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-59–DIP-63 |
| DIP-66 Loading, empty and error states, responsive layout, accessibility | DM | 7 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-60–DIP-63 |
| DIP-84 Dependency and licence list | DM | 9 | 2 | 3 | 5 | 3.2 | size S (as T16) | — |
| DIP-82 Update ADR-0001 and architecture documentation | AJ | 9 | 2 | 3 | 5 | 3.2 | size S (as T16) | — |
| DIP-83 Export final diagrams into the repository | AJ | 9 | 2 | 3 | 5 | 3.2 | size S (as T16) | — |
| DIP-96 Re-check the comparison of existing platforms on official sites | AJ | 9 | 2 | 3 | 5 | 3.2 | size S (as T16) | — |

Reasons: DIP-66 is interface polish (NFR-07, Should); DIP-68 was partly done in commit `3668e82` ("Remove sample data from the website"); DIP-82 and DIP-83 were largely done in the PA2 evidence update (ADR-0001 already states plain PostgreSQL with full-text retrieval; `diagrams/export.sh` exports all diagrams), so only a check remains; DIP-84, DIP-96 and DIP-67 are delivery and thesis quality items that can move after the release if needed (DIP-67 also carries NAT-07, which is "partly, to confirm with the supervisor").

**Outside the MVP plan** — not scheduled in Weeks 2–10 (Should requirements, dropped first under the descoping rule of PA2):

| Task (YouTrack) | Owner | Wk | O | M | P | E | Basis of the estimate | Depends on |
|---|---|---|---|---|---|---|---|---|
| DIP-42 Applications, shortlist and checklist API | AJ | 3 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | — |
| DIP-43 E-mail reminders for deadlines and tasks | DM | 6 | 3 | 5 | 8 | 5.2 | PA2 estimate T17 | DIP-41, DIP-42 |
| DIP-65 Connect application tracker, checklist and notification settings | DM | 6 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-42, DIP-43 |
| DIP-74 Reliability tests with fault injection | DM | 7 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-49, DIP-51 |
| DIP-73 Performance tests and tuning of slow queries | AJ | 7 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-77 environment or local |
| DIP-78 Database backups, health monitoring and logs | DM | 9 | 3 | 5 | 8 | 5.2 | size M (as T3, T17) | DIP-77 |

Reasons: FR-11 (DIP-42, DIP-65) and FR-12 (DIP-43, DIP-65) are Should; NFR-06 (DIP-73) and NFR-09 (DIP-74) are Should; DIP-78 (backups and monitoring) concerns a production service, while the MVP is a demonstration with synthetic data. **FR-13** (academic-direction recommendation, Should) is retained in the product roadmap but is outside the current implementation and evaluation scope; it is planned for a later stage after the core MVP is completed and validated. The recommender, AT-13, the W5 screen in Figma and the directions UI (PA2 tasks T9, T10, T18 and part of T11) are therefore not in the plan; only its design (mockup W5) exists.

Totals: stretch 26.4 h, outside the plan 31.2 h.

## 6. PA2 tasks and YouTrack cards

| PA2 task (report v12) | PA2 owner | YouTrack card(s) and assignee | Change |
|---|---|---|---|
| T3 Chunk builder and retrieval | DM | DIP-47 (Dinara) | — |
| T4 Advisor: validation, refusal, fault handling | DM | DIP-48, DIP-49 (Dinara); fault injection DIP-74 (Dinara, outside the plan) | Split across cards |
| T5 + T6 Question set; direction D run | DM | DIP-92 (Artur) | Owner per YouTrack |
| T7 Pilot dataset, own 10 programmes | DM | DIP-53, DIP-54 (Dinara) | — |
| T8 Direction B run | DM | DIP-89 labels (Dinara), DIP-90 run (Artur) | Run owner per YouTrack |
| T9, T10, T18 FR-13 (AT-13, recommender, W5 in Figma) | DM | none | Later stage (after the MVP) |
| T11 Advisor and directions UI | DM | DIP-63 advisor chat (Artur); directions UI none | Owner per YouTrack |
| T12 Consent and deletion | DM | DIP-52 (Artur) | Owner per YouTrack |
| T13 CI workflow | DM | DIP-69 (Artur) | Owner per YouTrack |
| T14 Direction E user study | DM | DIP-75 sessions (Artur), DIP-93 comparison (Dinara) | Split |
| T15 Report and demonstration | DM | DIP-97, DIP-21 (Dinara) | — |
| T16 Flagged record → Unknown | DM | none yet | Card to create |
| T17 E-mail reminders | DM | DIP-43 (Dinara) | Outside the plan |
| T19 Direction A re-check | DM | DIP-55 (Artur verifies the pilot dataset) | Owner per YouTrack |
| Dependency DIP-41 roadmap endpoints | AJ | DIP-41 (Dinara) | Owner per YouTrack |
