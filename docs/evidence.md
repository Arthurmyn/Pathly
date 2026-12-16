# Evidence index (PA2) and evidence log

This file has two parts. **Part A** is the index of the evidence required by the PA2 brief (Section 5: "Evidence expected in the repository"): for every item it names the file, what it contains, how an assessor can verify it, and its status. **Part B** is the evidence log of the problem (interviews, survey, observation) with the requirement change log; its IDs E1–E11 and RC1–RC11 are cited by the PA2 report.

The reference document is the PA2 report *PA2_Medeubek_Dinara_Pathly_v12.docx*. Implementation status is that of tag `pa2` (commit `3668e82`). Status values: **Complete** — the evidence exists and meets the item; **Partial** — it exists but something named in the "Status" column is missing; **Missing** — absent.

# Part A. Evidence index

| PA2 requirement | Evidence file | Description | Verification method | Status |
|---|---|---|---|---|
| 1. SRS | [requirements/srs.md](requirements/srs.md) | FR-01–FR-13, NFR-01–NFR-09, NAT-01–NAT-08 with unique IDs, priority (M/S), measurable acceptance criteria and status at tag pa2 (Done / Partial / Planned / Design done; FR-08 is Partial); standards check (ISO/IEC/IEEE 29148, 42010); legal references | `python3 docs/requirements/check_traceability.py` (all 30 IDs present, no old outcome names) | Complete |
| 1. SRS — traceability | [requirements/traceability.md](requirements/traceability.md) | Requirement → AT-01–AT-13 → automated test files → status; NAT → NFR/FR; requirement → pull request → deliverable | Same script: every linked test file exists; PR numbers and commits checked with `git log --merges` | Complete |
| 1. Backlog | [requirements/backlog.md](requirements/backlog.md) | YouTrack cards DIP-20, DIP-21, DIP-41–DIP-98 with assignee, column, requirement and plan status (committed, stretch, outside the plan); work without a card; owners that differ from PA2; completed items (17 PRs with commits) | Compare with the YouTrack board [DIP](https://udp.youtrack.cloud/dashboard?id=177-0); `git log --merges` | Partial: the cards carry no estimate or priority yet; T16 and the consent screen have no card; assessors need reader access to YouTrack |
| 2. Editable diagram sources | [../diagrams/](../diagrams/) ([README](../diagrams/README.md)) | Sources of Figures 1–8 and 14 of the report: Mermaid (`.mmd`), Graphviz (`.dot`), Python (`.py`) | Open each source; figure numbers in [architecture.md](architecture.md), Section 4; `python3 diagrams/check_state_diagram.py` compares the state diagram source with the code | Complete |
| 2. Diagram exports | [img/](img/) | PNG and SVG of every diagram, produced from the sources by [diagrams/export.sh](../diagrams/export.sh) | `sh diagrams/export.sh` (Python and Graphviz exports are byte-identical on re-run; Mermaid exports of the ERD and of the state list may differ only in internal element IDs). Figures 2–5, 7 and 14 are pixel-identical to the report; Figure 6 differs: its footer was corrected (see Known gaps, item 1) | Complete |
| 2. ADRs | [decisions/](decisions/) | ADR-0001 technology stack, ADR-0002 eligibility engine, ADR-0003 grounded advisor, ADR-0004 authentication and roles; each with context, decision, alternatives, rationale, trade-offs, consequences and status | Read the four files; status lines distinguish implemented (0001, 0002 except T16, 0004) from not implemented (0003) | Partial: supervisor confirmation of all four is pending |
| 3. Proof of concept | [prototype/proof-of-concept.md](prototype/proof-of-concept.md) | Riskiest component (matching engine and eligibility endpoint): purpose, code paths, how to run, results, what it shows, limitations; FR-08 is Partial until T16 | Run the two commands in its Section 2 with `TEST_DATABASE_URL` set | Complete (the proof of concept itself; FR-08 remains Partial) |
| 3. Tests and coverage | [../tests/backend/](../tests/backend/), [prototype/poc-test-run.txt](prototype/poc-test-run.txt) | 288 PoC tests, 98% line coverage of `app/domain/matching`; full suite 990 tests, 98% of `src/backend/app`; re-run on 16 Dec 2026, unedited output | Same commands as recorded in the output file; compare the totals | Complete |
| 3. Mockups | [prototype/README.md](prototype/README.md), [prototype/mockups-w1-w4.png](prototype/mockups-w1-w4.png), [prototype/fr13-directions.html](prototype/fr13-directions.html) | W1–W4 (onboarding, eligibility, roadmap, advisor with refusal) and W5 (FR-13, design only) | Open the images; open the HTML source of W5 in a browser | Partial: W1, W3, W4 are exports whose editable source is the Figma file, which must be shared with the assessors. W2 was corrected to the four outcomes and has an HTML source ([prototype/w2-eligibility.html](prototype/w2-eligibility.html)) |
| 3. API examples | [prototype/api-examples.md](prototype/api-examples.md) | Real requests and responses for authentication, catalogue, verification, profile and eligibility; the changed-source limitation; planned endpoints (FR-13, FR-10) called (404) and their designed payloads, labelled as designs | `python docs/prototype/generate_api_examples.py` regenerates the file from the running code | Complete (the advisor payload is not designed in the report; behaviour only) |
| 4. Verification plan | [evaluation.md](evaluation.md), [../evaluation/README.md](../evaluation/README.md) | Directions A–E and AT-13: metrics and targets, baselines B1–B5, data sets and ground truth, annotators, measurement conditions, protocols with pass criteria; matching-engine test catalogue; result files per run | Read Sections 9.1–9.5; acceptance criteria in the SRS | Partial: design complete; no run yet (runs in Weeks 4–8 of the plan); supervisor confirmation pending |
| 4. Effort estimate | [project-management/effort-estimate.md](project-management/effort-estimate.md) | Weeks 2–10 (Week 1 completed): three-point estimates for every card with their basis, capacity 130.5 h per member, buffers 1.1 h (DM) and 2.1 h (AJ), weekly load per member, stretch and out-of-plan cards, mapping of PA2 tasks T3–T19 to cards | `python3 docs/project-management/check_plan.py` re-computes every E, the totals per member, the weekly loads and the buffers | Partial: estimates of cards without a PA2 estimate are size-class proposals to be confirmed by the owners |
| 4. Sprint plan | [project-management/sprint-plan.md](project-management/sprint-plan.md) | Week 1 (completed) and Weeks 2–10 per member: objective, cards, dependencies, deliverables; sprints, milestones PA2, M1–M4, acceptance conditions, Definition of Done, Gantt chart | Read; Gantt source `diagrams/gantt.py` | Complete |
| 4. Risk register | [project-management/risk-register.md](project-management/risk-register.md) | R01–R13 with p, impact, score, cost, exposure, owner, trigger and response; financial estimate | `check_plan.py` re-computes score = p × I and exposure = p × cost | Complete |
| 4. Supervisor feedback record | [supervisor_feedback.md](supervisor_feedback.md) | Supervisor recommendations R1–R5 with decisions, evidence and outstanding points; commission comments K1–K6; items awaiting confirmation | Read Sections 11.1–11.4 | Partial: PA2 confirmation pending; outstanding points listed per recommendation |
| Supporting: interviews | [interview_records_e3_e4.md](interview_records_e3_e4.md) (E3), [interview_records_e5.md](interview_records_e5.md) (E5) | Date, role, format, questions, summary findings and the requirements they caused | Read; compare with Part B | Partial: per-question notes are not in the repository |
| Supporting: survey (K6) | [survey_e7_e11.md](survey_e7_e11.md), [data/survey_responses_anonymised.csv](data/survey_responses_anonymised.csv) | Exact wording of the 12 questions, respondent profile (Q1), collection period from the timestamps, results per question, anonymisation steps; anonymised responses of all 30 respondents | `python3 docs/data/survey_summary.py` recomputes the PA2 figures from the anonymised file | Partial: the form's introduction and consent text, the recruitment method, the complete answer options and the Q12 scale labels are not in the export |
| Supporting: AI use log | [ai-log.md](ai-log.md) | Use of AI to generate documents from the Git repository and the diploma document, with the source and the check of each document | Read | Complete |

## Verification log (16 Dec 2026)

All commands were run in the repository with `TEST_DATABASE_URL` set to a local PostgreSQL 16 database.

| Check | Command | Result |
|---|---|---|
| PoC tests and coverage | `python -m pytest tests/backend/test_matching_*.py tests/backend/test_eligibility_*.py --cov=src/backend/app/domain/matching --cov-report=term` | 288 passed; 98% (447 statements, 8 missed) |
| Full backend suite | `python -m pytest tests/backend --cov=src/backend/app --cov-report=term` | 990 passed; 98% (2,451 statements, 48 missed) |
| Documentation | `python3 docs/check_docs.py` | Links, anchors, table structure and repository paths of all Markdown files |
| Requirement IDs and test links | `python3 docs/requirements/check_traceability.py` | 30 IDs (FR 13, NFR 9, NAT 8); 16 test files linked, all exist |
| Plan and risk arithmetic | `python3 docs/project-management/check_plan.py` | 48 committed cards; DM 129.4 h, AJ 128.4 h of 130.5 h each; all scores and exposures agree |
| State diagram source | `python3 diagrams/check_state_diagram.py` | `record-status.mmd`, `ALLOWED_TRANSITIONS` and the expected set of `test_verification_rules.py`: 15 transitions each, identical. `record-status.py` compared by hand |
| Diagram exports | `sh diagrams/export.sh` | All exports regenerated |
| API examples | `python docs/prototype/generate_api_examples.py` | All implemented endpoints answered as documented; planned endpoints 404 |
| Tables of the data model | `grep "CREATE TABLE" src/backend/db/migrations/*.sql` | 15 tables, as in Figure 5 |
| Survey figures | `python3 docs/data/survey_summary.py` | 30 responses, 12 questions; all 9 figures quoted in PA2 and in E7–E11 match the data |
| Pull requests and commits of the report | `git log --merges`; `git cat-file -t <hash>` | All 17 PRs and their commits exist; approvals on GitHub were not checked from this environment |

## Known gaps and differences from the report

1. **Changed-source flag (FR-08 Partial).** At tag `pa2` a Verified record flagged for a changed source still gives Met (documented in the report) and, in addition, is **not listed** in the administrator queue, because the queue shows only records whose effective status is not Verified. The report (Section 5 and the footer of Figure 6) says the flag puts the record in the queue; the code does not. Evidence: [prototype/api-examples.md](prototype/api-examples.md), Section 4a. Fixed by T16. The repository versions of the SRS (FR-08 Partial) and of Figure 6 are corrected; the report still needs the same correction.
2. **Survey (K6).** The exact question wording and the respondent profile are now in [survey_e7_e11.md](survey_e7_e11.md), taken from the original Google Forms export (16 Dec 2026). The report says they are in this file; they are in the survey record it links to. The collection period in the report (16–23 Oct 2026) differs from the timestamps (22–23 Oct 2026). Still not available: the introduction and consent text of the form, the recruitment method, the complete answer options and the Q12 scale labels.
3. **Interviews E3 and E5.** Both have a record with the summary findings; the per-question notes are not in the repository.
4. **YouTrack and reviews.** Items marked "new" in the backlog have no card yet; assessors need reader access to the board. Reviewers of the pull requests are not in Git and could not be read from GitHub here; [CONTRIBUTION_LOG.md](CONTRIBUTION_LOG.md) says so instead of naming them. The report's statement that all 17 pull requests were approved by A. Jaxygaliyev is therefore not verified by the repository.
5. **Figma.** The editable source of mockups W1–W4 is outside the repository.
6. **PR #17 — resolved.** The task is DIP-4: the branch `DIP-4-evidence-log` and the pull request title in merge commit `8eede35` use DIP-4; only the message of commit `8803f2c` says DIP-3 (a typo, not rewritten). The report (DIP-4) is correct. See [CONTRIBUTION_LOG.md](CONTRIBUTION_LOG.md), Section 3.
7. **Validation gap found while generating the API examples.** An `exam_required` requirement accepts a non-string value; see [prototype/proof-of-concept.md](prototype/proof-of-concept.md), Section 5.
8. **FR-08 status in the report.** The FR table of the report says "Done for non-Verified data; open: …", while its Section 10.2 says "Partial". The repository uses Partial everywhere.

# Part B. Evidence of the relevance

## 2.1. Evidence Log

One row per source of evidence. Records of the interviews: [E3](interview_records_e3_e4.md), [E5](interview_records_e5.md). The survey (E7–E11) is documented in [survey_e7_e11.md](survey_e7_e11.md) (question wording, respondent profile, results) with the anonymised responses in [data/survey_responses_anonymised.csv](data/survey_responses_anonymised.csv). Its period, 22–23 October 2026, is taken from the response timestamps; earlier versions of this log and the PA2 report give 16–23 October.

| ID | Date | Participant or Source | Format | Status | Main Findings | Requirement or Change It Caused |
|---|---|---|---|---|---|---|
| E1 | October 2026 | Supervisor | Written review | Done | The supervisor considered the problem relevant and the unified applicant journey promising. The proposal required a clearer scope, ERD, activity and sequence diagrams, and a stronger evaluation plan. | Reduced the scope to core features, expanded the system diagrams, and added an evaluation plan. |
| E2 | 8 October 2026 | Public admission pages of universities and the Bolashak programme | Observation | Done | Admission information is distributed across university websites and government portals. Requirements vary by programme and admission pathway. | Store programme-specific requirements with official source URLs and verification dates (FR-05). |
| E3 | 12 October 2026 | Third-year Bachelor's student at Astana IT University (applicant) | Semi-structured interview | Done | The applicant found it difficult to compare universities, check eligibility, and identify required documents. | Add applicant profiles, programme comparison, and personalised roadmaps. |
| E4 | — | Withdrawn: no separate interview was held | — | Withdrawn | Not used as evidence: no interview was held for this entry. The text recorded before the withdrawal is in the Git history (commit 8803f2c). | None (RC4 re-traced to E9 and E3) |
| E5 | 13–14 October 2026 | Admissions mentor based in the USA who helps applicants apply to universities abroad | Semi-structured interview | Done | The participant highlighted frequent questions about eligibility, documents, and changing requirements. | Provide programme-specific requirements and clear eligibility explanations. The AI advisor must use verified information and provide source references. |
| E6 | — | Withdrawn: no separate interview was held | — | Withdrawn | Not used as evidence: no interview was held for this entry. The text recorded before the withdrawal is in the Git history (commit 8803f2c). | None (RC6 re-traced to objective O1) |
| E7 | 22–23 October 2026 | University admission survey (30 respondents) | Online questionnaire | Done | 43.3% reported difficulty finding accurate and up-to-date admission information, while 40% reported that information was scattered across different websites. | Develop a centralised programme database with admission requirements, official source links, and verification statuses. |
| E8 | 22–23 October 2026 | University admission survey (30 respondents) | Online questionnaire | Done | 60% selected reliable information about programmes and scholarships as the most helpful type of support. | Prioritise reliable, verified programme and scholarship information in the MVP. |
| E9 | 22–23 October 2026 | University admission survey (30 respondents) | Online questionnaire | Done | 50% wanted a personalised admission plan with deadlines, and 43.3% wanted reminders about documents and next steps. | Implement personalised admission roadmaps, deadline tracking, document checklists, and reminders. |
| E10 | 22–23 October 2026 | University admission survey (30 respondents) | Online questionnaire | Done | 36.7% selected eligibility checking as helpful support; 40% reported difficulties related to meeting one or more admission requirements. | Implement eligibility matching that identifies unmet and uncertain requirements and explains the results. |
| E11 | 22–23 October 2026 | University admission survey (30 respondents) | Online questionnaire | Done | 76.7% rated a platform combining admission information, eligibility checking, planning, and reminders as 5/5; the remaining 23.3% rated it 4/5. | Treat the results as preliminary evidence of user interest and evaluate the prototype's usability and usefulness. |

Two semi-structured interviews were held (E3 and E5); E4 and E6 are kept in the table only as withdrawn entries and are not used as evidence. The interviews lasted approximately 10–20 minutes. Participants were recorded by role rather than by name. The interviews covered five questions: which sources were used to find requirements; which requirement or deadline was hardest to find; how eligibility was assessed and how confident the participant felt; whether outdated or contradictory information had been encountered; and what would be needed to trust an assistant answering admission questions.

Each finding was recorded alongside the requirement or design change it informed. Survey results were analysed separately from interview findings.

## 2.2. Verified Findings and Assumptions

F = finding supported by the evidence in 2.1, within its sample; A = assumption still to be verified.

| ID | Statement | Status | Evidence or Planned Verification |
|---|---|---|---|
| F1 | Admission information is distributed across multiple channels. | Verified within the reviewed sample | Observation E2 |
| F2 | Requirements differ by programme and admission pathway. | Verified within the reviewed sample | Observation E2 |
| F3 | An expert considers the problem relevant and the unified applicant journey promising. | Verified as expert opinion | Supervisor review E1 |
| F4 | Survey respondents report difficulties finding accurate and up-to-date admission information. | Verified within the survey sample | Survey E7; 43.3% reported this difficulty |
| F5 | Survey respondents value reliable information about programmes and scholarships. | Verified within the survey sample | Survey E8; 60% selected this type of support |
| F6 | Survey respondents value personalised planning and deadline reminders. | Verified within the survey sample | Survey E9 |
| F7 | Survey respondents expressed high perceived usefulness for a platform combining the proposed features. | Verified within the survey sample | Survey E11 |
| A1 | Applicants find it difficult to determine their eligibility and identify missing requirements. | Partially supported; further validation needed | Interviews E3, E5 and survey E10 |
| A2 | Applicants encounter outdated or contradictory admission information. | Assumption requiring further verification | Interviews E3, E5; document specific examples if available |
| A3 | Applicants will trust an AI advisor if it provides source links and verification dates. | Assumption requiring further verification | Interview responses; analyse explicit statements about trust |
| A4 | Personalised roadmaps will improve application preparation compared with manual planning. | Assumption requiring evaluation | Compare platform-assisted and manual planning in the evaluation study |

Survey findings describe the 30 respondents and should not be generalised to all applicants. Findings from interviews should be treated as qualitative evidence from the participants interviewed, rather than as estimates of prevalence across the applicant population.

## 2.3. Requirement Change Log

Each change to the requirements and the evidence that caused it.

| ID | Evidence | Requirement or Change | Rationale |
|---|---|---|---|
| RC1 | E1 | Narrow the MVP scope and document the architecture and evaluation plan. | The supervisor requested a clearer project scope, diagrams, and measurable evaluation criteria. |
| RC2 | E2 | FR-05: Store programme-specific admission requirements with official source URLs and verification dates. | Requirements vary across programmes and information sources. |
| RC3 | E3 | Support applicant profiles, programme comparison, and personalised roadmaps. | The applicant reported difficulty comparing options and assessing eligibility. |
| RC4 | E9, E3 (re-traced; E4 withdrawn) | Provide application checklists, deadline tracking, source links, and verification dates. | The participant reported difficulty remembering documents and deadlines. |
| RC5 | E5 | Provide clear eligibility explanations and source-grounded AI responses. | Applicants frequently ask about eligibility, documents, and changing requirements. |
| RC6 | Proposal objective O1 (E6 withdrawn) | Support Bachelor's, Master's, and Doctoral/PhD programmes and explain missing requirements. | Product scope from objective O1; no interview evidence. The pilot and the evaluation cover Master's programmes only. |
| RC7 | E7 | Centralise programme information and expose verification status. | Survey respondents reported fragmented and difficult-to-find information. |
| RC8 | E8 | Prioritise reliable programme and scholarship information. | Reliable information was the most frequently selected support option. |
| RC9 | E9 | Include personalised roadmaps, deadline tracking, document checklists, and reminders. | Respondents valued structured planning and reminders. |
| RC10 | E10 | Implement requirement-by-requirement eligibility matching with clear statuses and explanations. | Respondents reported eligibility-related difficulties and selected eligibility checking as useful support. |
| RC11 | E11 | Evaluate usability and perceived usefulness with users. | Respondents rated the proposed combination of features positively, but actual usefulness must be tested with a working prototype. |

## 2.4. Summary

The evidence collected so far indicates that applicants need clearer access to admission information, help comparing programmes, and support organising application requirements and deadlines. The supervisor's feedback also supports narrowing the project scope and establishing a measurable evaluation plan.

These findings inform Pathly's central programme catalogue, source-verification model, eligibility analysis, personalised roadmap, and AI advisor. However, assumptions about trust in AI and the actual improvement produced by personalised roadmaps remain subject to further evaluation.