# 11. Supervisor Feedback Log and Decisions

The supervisor, Altynbek Seitenov, assessed the proposal positively. The problem was considered relevant, and the unified platform supporting applicants throughout the admission process was viewed as promising. The combination of admission requirements, personalised roadmaps, AI assistance, and human support was appreciated. The project was approved for the first pre-defence.

## 11.1. Supervisor Recommendations and Decisions

The recommendations R1–R5 and the decisions are those recorded in the project proposal (Section 11) and in the first version of this file (PR #15, October 2026); their wording is not changed. The columns "Evidence in the repository" and "Outstanding" were added on 16 Dec 2026 from the state of the repository; they are a check of what exists, not new comments by the supervisor.

| ID | Recommendation | Decision and change (as recorded) | Where (proposal sections) | Evidence in the repository | Outstanding |
|---|---|---|---|---|---|
| R1 | Link the literature to the proposed solution. Explain existing achievements, limitations, design implications, and differences from Common App and Studyportals. Verify bibliographic details and distinguish system integration from research contributions. | Accepted. Added structured analysis of methods and limitations, a findings-to-design table, contributions C1–C5, and verified references. | 3.2–3.6 and 4 | [literature_review.md](literature_review.md) (3.2 structured analysis, 3.3 synthesis, 3.5 gap and contribution, "Summary of Findings" table, 3.6 references); [existing_system_comparison.md](existing_system_comparison.md) (Common App, Studyportals, Bolashak, LLM assistants) | The contributions C1–C5 are in the proposal document but not in the repository text (literature_review.md states the contribution in prose without C1–C5). |
| R2 | Clarify the final product and its core functionality. Separate core features from secondary features and explain the applicant journey. | Accepted. Defined core, supporting, future, and out-of-scope features. The applicant journey is represented in scenarios and mockups. | 1.6 and 8 | [proposal.md](proposal.md) 1.6 (feature priorities, user journey); [requirements/srs.md](requirements/srs.md) (Must/Should); [prototype/README.md](prototype/README.md) (mockups W1–W5) | — (W2 corrected to the four outcomes on 16 Dec 2026, [prototype/w2-eligibility.html](prototype/w2-eligibility.html)) |
| R3 | Add ERD, activity, and sequence diagrams. Explain how verified, missing, and outdated data are handled. | Accepted. Added three diagrams and a five-state data-status model. | 7.5–7.7 and 6.3 | [../diagrams/](../diagrams/) and [img/](img/): erd-key.dot, erd.mmd, activity.py, sequence.mmd, record-status.py and .mmd; the status model is implemented in `src/backend/app/domain/records.py` and `src/backend/app/domain/verification.py` | A Verified record flagged for a changed source is handled only after T16 ([prototype/proof-of-concept.md](prototype/proof-of-concept.md), Section 5). |
| R4 | Explain how the effectiveness of the proposed system will be measured. | Accepted. Defined evaluation questions EQ1–EQ5, datasets, metrics, baselines, and success criteria. | 9 | [evaluation.md](evaluation.md): EQ1–EQ5 replaced in PA2 by directions A–E and AT-13 (mapping in 9.1) | No evaluation run yet (runs in Weeks 4–8 of the plan); the PA2 design awaits supervisor confirmation (11.4). |
| R5 | Clarify individual contributions and explain how they will be demonstrated. | Accepted. Added a responsibility table and evidence through GitHub, YouTrack, and project documentation. | 10.2 | [project_management.md](project_management.md) 10.2 (responsibility table); [requirements/backlog.md](requirements/backlog.md) Section 4 (17 merged pull requests with commits); [CONTRIBUTION_LOG.md](CONTRIBUTION_LOG.md) | [CONTRIBUTION_LOG.md](CONTRIBUTION_LOG.md) now lists every merged pull request with branch, commits, author and merger (from Git); the reviewer of each pull request still has to be taken from GitHub. |

## 11.2. Summary of Decisions

The supervisor's recommendations were accepted and translated into changes to the literature review, system scope, architecture documentation, evaluation plan, and contribution records. These changes aim to make the research gap clearer, define the intended MVP, explain the handling of admission data, and establish an evaluation approach.

The implementation and evaluation outcomes should be documented separately as the project progresses.

## 11.3. Pre-defence commission comments and PA2 changes (December 2026)

Source: PA2 report *PA2_Medeubek_Dinara_Pathly_v12.docx*, Section 11. The commission recommended proceeding and listed the revisions K1–K6. The table records what was done, where the evidence is, and what is still open. "Done in the documents" means the change is in the report and in this repository; it does **not** mean that the commission or the supervisor has accepted it.

| ID | Comment | Action taken | Evidence in the repository | Open |
|---|---|---|---|---|
| K1 | Narrow the scope | MVP limited to the Must features and a Master's-only pilot of 20 programmes (fallback 10) from institutions on the Bolashak recommended list in Bolashak 2026 priority specialities; other levels and features are Should or future | [requirements/srs.md](requirements/srs.md) (FR-04, scope paragraph), [requirements/backlog.md](requirements/backlog.md) | Pilot data not entered yet (DIP-53, DIP-54, Weeks 2–3) |
| K2 | One wording and one outcome model everywhere | Four outcomes (Met, Not met, Pending, Unknown) and five statuses in all documents and in the API | [requirements/srs.md](requirements/srs.md), [prototype/api-examples.md](prototype/api-examples.md) | W2 corrected to the four outcomes on 16 Dec 2026 ([prototype/README.md](prototype/README.md)); open in the matching engine: flagged records must give Unknown (T16) |
| K3 | Reflect FR-13 in the architecture or move it to Should | FR-13 is Should, rule-based, planned for a later stage after the MVP, and shown in use cases, components, ERD, alignment table, mockup W5 and the API design | [architecture.md](architecture.md), [prototype/fr13-directions.html](prototype/fr13-directions.html), [prototype/api-examples.md](prototype/api-examples.md) Section 6 | Implementation planned for a later stage after the MVP; AT-13 not scheduled for PA2 |
| K4 | Compare LLMs and retrieval methods by criteria | Comparison with six criteria (report Section 4.1); decision in ADR-0003 | [decisions/ADR-0003-grounded-advisor.md](decisions/ADR-0003-grounded-advisor.md) | — |
| K5 | Specify interviews (exact role, date); update A1/A2 | Two interviews held: E3 (12 Oct 2026, third-year Bachelor's student at AITU) and E5 (13–14 Oct 2026, admissions mentor based in the USA); E4 and E6 withdrawn from the log; A1 partially supported (E3, E5, survey E10); A2 still needs verification | [evidence.md](evidence.md), [interview_records_e3_e4.md](interview_records_e3_e4.md), [interview_records_e5.md](interview_records_e5.md) | The per-question notes of E3 and E5 are not in the repository; the records contain the summary findings only |
| K6 | Add respondent profile and question wording to the survey | From the original Google Forms export: exact wording of all 12 questions, respondent profile (Bachelor's degree graduates 11, undergraduate students 11, Master's students or graduates 5, high school students 2, Doctoral student or graduate 1), period 22–23 Oct 2026 from the timestamps, results per question; anonymised responses published | [survey_e7_e11.md](survey_e7_e11.md), [data/survey_responses_anonymised.csv](data/survey_responses_anonymised.csv), [evidence.md](evidence.md) E7–E11 | The report gives the period as 16–23 Oct 2026 (to correct). Not in the export: the form's introduction and consent text, recruitment method, complete answer options, Q12 scale labels |

## 11.4. Items awaiting supervisor confirmation (PA2 design review)

None of the items below has been confirmed yet. The outcome will be recorded here with the date and the supervisor's decision.

| # | Item | Where | Status |
|---|---|---|---|
| 1 | National requirements NAT-01–NAT-08 and their mapping | [requirements/srs.md](requirements/srs.md), Section 3 | Pending |
| 2 | FR-13 moved to Should | [requirements/srs.md](requirements/srs.md) | Pending |
| 3 | Evaluation design: directions A–E, metrics, baselines, data sets, protocols | [evaluation.md](evaluation.md) | Pending |
| 4 | ADR-0001–ADR-0004 | [decisions/](decisions/) | Pending |
| 5 | Second labeller of the FR-13 profiles (the supervisor, or a person the supervisor names) | [evaluation.md](evaluation.md), Section 9.3 | Pending |
| 6 | Withdrawal of interview entries E4 and E6 | [evidence.md](evidence.md) | Pending |
| 7 | Ten-week plan, effort estimate and risk register (renumbered on 16 Dec 2026: Week 1 completed, Weeks 2–10 planned; FR-11, FR-12, FR-13 and the NFR-06/NFR-09 test cards outside the plan) | [project-management/](project-management/) | Pending |

