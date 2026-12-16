# Sprint plan (10 weeks)

> Consistent with the PA2 report *PA2_Medeubek_Dinara_Pathly_v12.docx* (Sections 8.1 and 8.2). Implementation status is the state of the repository at tag `pa2` (commit `3668e82`), not the diploma text. "Section N" in the text below refers to the PA2 report; repository files are linked.

![Ten-week plan](../img/gantt.png)

*Ten-week plan, Figure 14 of the report (source: [diagrams/gantt.py](../../diagrams/gantt.py)).*

## 1. Week-by-week plan

The working plan of the student: tasks, the result that closes the week and the hours. Every week ends with the YouTrack board updated with actual hours, all work merged through an approved pull request and a short progress note to the supervisor.

| Wk | Tasks of D. Medeubek | Result that closes the week | Hours | Status |
|---|---|---|---|---|
| 1 | Proposal, problem statement, interviews and survey (evidence E1–E11) | proposal.md, evidence.md, interview records (PR #16, #17, #12) | 15 (norm) | Done |
| 2 | Literature review, system comparison, evaluation plan, project management, supervisor feedback log, PA1 report | PR #10, #11, #13, #14, #15, #18 merged; PA1 submitted | 15 (norm) | Done |
| 3 | SRS, ADR-0002–0004; auth, roles, requirement and deadline domain models | PR #28, #29, #30 merged; tests green | 15 (norm) | Done |
| 4 | Admin and catalogue APIs; matching engine PoC; eligibility endpoint; PA2 | PR #34–#36, #38, #40; 288 PoC tests, 98% coverage; tag pa2 | 15 (norm) | Done |
| 5 | T7 own 10 pilot programmes; T12 consent and deletion; T13 CI | 10 programmes Verified with Tier 1 sources; CI runs on every PR | 14.1 | Planned |
| 6 | T3 retrieval; T16 flag → Unknown; T18 W5 into Figma; T8 direction B | M1 (see below) | 14.3 | Planned |
| 7 | T4 advisor validator and refusal; T5 question set; T19 direction A | AT-10 passes on the 10 unanswerable questions; A re-check reported | 15.1 | Planned |
| 8 | T10 direction recommender; T9 AT-13; T17 reminders | M2 (see below) | 13.6 | Planned |
| 9 | T11 UI connected to the API; T6 direction D | D results with B4 and B5 in evaluation/results | 13.5 | Planned |
| 10 | T14 direction E user study; T15 report and demonstration | M3 (see below) | 14.4 | Planned |

## 2. Sprints, milestones, acceptance conditions and Definition of Done

| Weeks | Sprint goal | Milestone | Acceptance condition (all must hold) |
|---|---|---|---|
| 1–2 | S1 Problem and evidence | PA1 | Proposal, evidence log, literature review and system comparison merged (PR #10–#18); PA1 submitted — met |
| 3–4 | S2 Specification and riskiest component | PA2 | SRS with IDs and acceptance criteria; ADR-0001–0004; matching PoC with ≥ 90% coverage of app/domain/matching; tag pa2 — met (98%) |
| 5–6 | S3 Data and grounding foundation | M1 | ≥ 10 own programmes Verified with Tier 1 sources (20 with AJ); retrieval returns only Verified records in unit tests; direction B run stored in evaluation/results; consent and deletion merged; CI green on main |
| 7–8 | S4 AI features | M2 | AT-10: all 10 unanswerable questions refused and a dry run of the 50 answerable ones stored; AT-13: 10/10 expected directions in the top three; direction A re-check reported |
| 9–10 | S5 Integration and delivery | M3 | S1–S4 pass end-to-end on the demonstration; D and E results with baselines in evaluation/results; README complete; tag final; report and demonstration ready |

**Definition of Done for every sprint item:** (1) code or document merged through a pull request approved by the other member; (2) the automated tests pass locally and, from Week 5, in CI; (3) changed domain modules keep ≥ 90% line coverage; (4) the acceptance test of the linked requirement passes, or its result is recorded in evaluation/results; (5) docs/architecture.md, README or docs/evaluation.md updated where the change affects them; (6) no secrets in the diff; (7) the YouTrack card is moved to Done with its actual hours. A sprint is done when all its items meet this definition and the sprint goal is shown to the team member.



Deliverables per milestone: PA1 and PA2 are delivered (tag `pa2`); M1–M3 are planned. Evaluation results will be stored in `evaluation/results/` (not created yet: no run has taken place).
