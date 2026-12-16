# Effort estimate

> Consistent with the PA2 report *PA2_Medeubek_Dinara_Pathly_v12.docx* (Section 8). Implementation status is the state of the repository at tag `pa2` (commit `3668e82`), not the diploma text. "Section N" in the text below refers to the PA2 report; repository files are linked.

Three-point estimates in hours, E = (O + 4M + P) / 6. The arithmetic of every row and the totals is re-computed by [check_plan.py](check_plan.py).

**Capacity.** The course load is 150 h per student over 10 weeks (15 h per week). Weeks 1–4 are completed (PA1, PA2); their effort is reported at the course norm of 15 h per week because hours were not logged in that period. The remaining Weeks 5–10 give 6 × 15 = 90 h. Fixed overhead is 0.5 h per week (reviews of the team member’s pull requests, board update, progress note to the supervisor) = 3 h, which leaves **87 h for tasks**, or 14.5 h per week. **Effort estimate.** Three-point estimates in hours, E = (O + 4M + P) / 6; each estimate includes tests and the pull request. Actual hours are logged on the YouTrack cards from Week 5 and compared with E at each sprint end. The plan covers the student’s own tasks; the team member’s tasks it depends on are listed in the dependency table below.

| Task (YouTrack) | O | M | P | E | Wk | Owner | Depends on |
|---|---|---|---|---|---|---|---|
| T7 Pilot dataset, own 10 programmes (new) | 6 | 9 | 14 | 9.3 | 5 | DM | Admin API (done) |
| T12 Consent and deletion; T13 CI workflow (new) | 3 | 4.5 | 8 | 4.8 | 5 | DM | — |
| T3 Chunk builder and retrieval (DIP-47) | 3 | 5 | 8 | 5.2 | 6 | DM | T7 |
| T16 Flagged record → Unknown; W2 badge fix (new) | 2 | 3 | 5 | 3.2 | 6 | DM | — |
| T18 W5 screen into the Figma prototype (new) | 1 | 1.5 | 3 | 1.7 | 6 | DM | Fig. 11 (done) |
| T8 Direction B run (new) | 3 | 4 | 6 | 4.2 | 6 | DM | T7, T16 |
| T4 Advisor: citation validation, refusal, fault handling (new) | 5 | 8 | 13 | 8.3 | 7 | DM | T3, DIP-44 |
| T5 60-question set with references (new) | 3 | 5 | 8 | 5.2 | 7 | DM | T7 |
| T19 Direction A: re-check of the team member’s records (new) | 1 | 1.5 | 2.5 | 1.6 | 7 | DM | AJ’s 10 programmes |
| T10 Direction recommender FR-13 (new) | 3 | 5 | 8 | 5.2 | 8 | DM | T7, DIP-45 |
| T9 AT-13: 10 profiles and run (new) | 2 | 3 | 5 | 3.2 | 8 | DM | T10 |
| T17 E-mail reminders (DIP-43) | 3 | 5 | 8 | 5.2 | 8 | DM | DIP-41 |
| T11 Advisor and directions UI (new) | 4 | 7 | 11 | 7.2 | 9 | DM | T4, T10 |
| T6 Direction D: Pathly vs B4, B5 (new) | 4 | 6 | 10 | 6.3 | 9 | DM | T4, T5 |
| T14 Direction E user study, SUS (new) | 5 | 7 | 10 | 7.2 | 10 | DM | T11, DIP-41 |
| T15 Report and demonstration (DIP-21) | 5 | 7 | 10 | 7.2 | 10 | DM | All |
| Total Weeks 5–10 |  |  |  | 85.0 |  |  | Task capacity 87 h; buffer 2.0 h |

DM = D. Medeubek, AJ = A. Jaxygaliyev.

**Weekly load and transfer rule.** Task hours per week: W5 14.1, W6 14.3, W7 15.1, W8 13.6, W9 13.5, W10 14.4 (limit 14.5 h). A week may exceed the limit by at most 1 h only if the following week has the same spare time. In the previous version Week 6 (15.8 h) borrowed 1.3 h from Week 7; this is removed because the W5 mockup already exists, which reduces T18 to copying the screen into Figma (1.7 h instead of 3.2 h). Week 7 now borrows 0.6 h from Week 8 (13.6 h, 0.9 h spare) for T19. **Descoping rule** (fixed in advance, Should items first): if a sprint ends behind plan, T17 (5.2 h) is dropped first, then the FR-13 part of T11 (about 2 h) and T9 is reduced to 5 profiles (about 1.6 h); together 8.8 h.
