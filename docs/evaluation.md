# 9. Verification and Evaluation Plan

> Consistent with the PA2 report *PA2_Medeubek_Dinara_Pathly_v12.docx* (Section 7); owners and weeks of the runs follow the YouTrack plan of 16 Dec 2026 ([project-management/sprint-plan.md](project-management/sprint-plan.md)). This version replaces the PA1 plan (questions EQ1–EQ5, kept in the Git history at tag `pa2`); the mapping is in Section 9.1. Section 9.5 (matching-engine test catalogue) is unchanged. No evaluation run has taken place yet; results will be stored in `evaluation/results/`. The design is awaiting supervisor confirmation ([supervisor_feedback.md](supervisor_feedback.md), 11.4).

## 9.1. Evaluation directions and the PA1 labels

The evaluation follows Chapter 4 of the diploma text, where five directions A–E replace the labels EQ1–EQ5 of the proposal and of PA1. The mapping below is used in all project documents.

| Label in the proposal and PA1 | Question | Label now | Reason |
|---|---|---|---|
| EQ1 | Are direction and programme suggestions relevant? (FR-13) | AT-13 | FR-13 is outside the current implementation and evaluation scope; AT-13 is not scheduled for PA2 and is run when FR-13 is implemented |
| EQ2 | Is eligibility correct? (FR-08) | B | Same question |
| EQ3 | Is the roadmap useful? (FR-09) | C | Same question |
| EQ4 | Is Pathly better than manual planning? (RQ2) | E | Same question |
| EQ5 | Is the advisor grounded? (RQ1) | D | Same question |
| — | Is the programme data correct and current? | A | New: data quality is measured separately from decision quality |

Data, baselines, metrics and protocol are fixed in docs/evaluation.md and evaluation/README.md before any run, and targets are not changed after a measurement without a stated reason. Tests: unit and API (pytest, running), end-to-end S1–S4 (Playwright, after frontend connection), AI test sets (scripted runs), security audit test, usability sessions.

## 9.2. Directions, metrics, targets and baselines

| ID | Question | Metric and target | Baseline |
|---|---|---|---|
| A | Is the programme data correct, sourced and current? (FR-05, FR-07) | Share of sampled values equal to the official source ≥ 95%; 100% with source and status; 100% of expired records Stale in the time-travel test | Manual check by the second member |
| B | Is eligibility and gap analysis correct? (FR-08) | Accuracy ≥ 95%; false-Met rate ≤ 2%; macro-F1 over outcomes; 100% of non-Verified and flagged records Unknown | B1 keyword filter; B2 manual determination |
| C | Are roadmaps correct and useful? (FR-09) | Next-action correctness ≥ 80%; 0 dependency or deadline violations; mean rating ≥ 4/5 | B3 roadmap: written by hand from official websites, for the same pairs, by the member who did not build the generator |
| D | Are advisor answers reliable and sourced? (FR-10, NFR-03) | Correctness ≥ 90%; citation precision; refusal accuracy ≥ 90%; 0 unsupported deadlines and 0 unsupported rules; unsupported claim rate (UCR) lower than B4 and B5 | B4 same LLM without retrieval; B5 retrieval without status filter and validation |
| E | Does the platform improve planning? (RQ2, NFR-07) | Per participant and condition: completion time, checklist completeness, error count; SUS ≥ 70 | B3: the same participants do the same kind of task with official websites only, without the platform |
| AT-13 | Does FR-13 rank the expected direction? (Should; not scheduled for PA2) | Reference direction (or an accepted second direction) in the top three for every profile: 10/10, or 5/5 if T9 is reduced; matched fields shown for every recommendation | B1: keyword match of the profile field to the direction name |

Formulas: accuracy = correct outcomes / all evaluated requirements; false-Met = Met outputs whose reference is not Met / outputs returned as Met (because non-Verified, expired and flagged requirements must be Unknown, a false Met can only come from a Verified record); macro-F1 = mean F1 over Met, Not met, Pending, Unknown; next-action correctness = roadmaps whose first task equals the experts’ choice / roadmaps; correctness (D) = answerable questions answered correctly with ≥ 1 valid citation / answerable questions; citation precision = citations supporting the statement / citations; refusal accuracy = refused unanswerable / unanswerable; UCR = unsupported factual claims / factual claims.

Acceptance criteria of each requirement (AT-01–AT-13) are in [requirements/srs.md](requirements/srs.md); the requirement → test mapping is in [requirements/traceability.md](requirements/traceability.md).

## 9.3. Data sets, ground truth and annotators

| Data set | Size and content | Ground truth: who and how | Independence and agreement | Frozen |
|---|---|---|---|---|
| Pilot programme data (A) | 20 Master’s programmes (fallback 10) with requirements, deadlines, sources, statuses | Entered from Tier 1 pages by the member who owns the record | A random sample of ≥ 50 values re-checked by the other member, who did not enter them | Snapshot tag before runs B–D |
| Synthetic profiles (B, C) | 10 profiles with edge cases (threshold values, missing language score, other GPA scale, expected degree, planned exam) × 5 programmes = 50 pairs; the 5 programmes contain requirements in every status: Verified, Unverified, Stale, Missing, Conflict and Verified with a changed-source flag | Reference outcome per requirement by both members independently from the official source | Cohen’s κ reported; disagreements resolved by discussion; a random 10% re-checked by a third person (supervisor or expert) | Before T8 |
| Roadmap reference (C) | Expected first action and task set per pair | Prepared by both members; rated by two experts | Experts do not see which roadmap is Pathly’s | Before the expert session |
| Advisor question set (D) | 60 questions: 25 requirement, 15 deadline, 10 documents (answerable); 4 stale or conflicting, 3 outside the catalogue, 3 outside admission | Reference answer with record ID, value and date written by D. Medeubek, checked by A. Jaxygaliyev | Two annotators label each factual claim; κ reported; answers anonymised and shuffled across Pathly, B4, B5 | Before T6 |
| FR-13 profiles (AT-13) | For the later stage: 10 synthetic profiles written by A. Jaxygaliyev from one template (education, GPA, skills, interests, career goals): 7 with one clearly dominant direction and 3 borderline cases; directions are the active ones in the catalogue (e.g. Data Science, Computer Science, Business Analytics, Cybersecurity); the author’s intended direction is not used as a label | Two labellers who did not write the profiles: D. Medeubek and the supervisor (to be confirmed at the design review). Each chooses one expected direction per profile from the written labelling guide and the official programme descriptions, without seeing the weights or any scorer output; for a borderline profile a second acceptable direction may be marked | Cohen’s κ on the first choice reported; disagreements resolved by discussion; the reference is the agreed direction plus a second direction only if both labellers accepted it; stored in evaluation/at13_labels.csv | Labels committed before the scorer is run (Week 8); the weights are fixed in T10 from the direction criteria and are not tuned on these profiles |
| User study (E) | ≥ 8 volunteers who are not team members; two equivalent cases (profile + programme) X and Y from the pilot | Reference answer per task (requirements, outcomes, deadline, first action) prepared by both members from Tier 1 sources | Participants identified by number only; no names stored; reference checked by the second member | Before T14 |

## 9.4. Measurement conditions

**Environment.** Backend and PostgreSQL 16 run with Docker Compose at a fixed Git tag of the evaluation; the pilot data snapshot is restored from the same tag; the system date is fixed to the evaluation day for B and C and moved past validity dates for the time-travel test of A. **LLM runs (D, onboarding).** One model name and version for Pathly, B4 and B5, temperature 0, the same prompt template and token limits; all recorded with the results. **Performance (NFR-06).** Measured on the deployed demonstration: 20 requests per page and 20 advisor questions; the 95th percentile is reported. **Usability (E).** Same laptop and browser for every participant, counterbalanced order (half start with the platform, half with official websites), a written task card, no help during the task. **Repetition.** Runs are repeated after any change to the engine, data or prompts; every result file in evaluation/results carries the commit hash, date and model name.

## 9.4a. Evaluation protocols

| Step | A programme data (DIP-55, AJ, Week 4) | B eligibility (labels DIP-89, DM, Week 5; run DIP-90, AJ, Week 8) | C roadmap (DIP-91, DM, Week 8) |
|---|---|---|---|
| Procedure | Draw the random sample after records are Verified; the other member compares each value with the official page; move the system date past validity dates; simulate a changed source hash | Call GET /applications/{id}/eligibility for all 50 pairs; compare each requirement with the reference; B1: shortlist by keyword filter; B2: volunteers determine eligibility from official pages with a timer | Generate roadmaps for the 50 pairs; check dependencies and dates by script; two experts (an admissions consultant and a recent applicant) rate the Pathly and B3 roadmaps 1–5 without knowing which is which |
| Scoring | Share of correct values; share with source and status; share of expired records shown Stale; changed hash flagged | Per requirement of the 50 pairs: outcome and explanation present; accuracy, false-Met, macro-F1 (reported, no threshold); share of Unverified, Stale, Missing, Conflict and flagged requirements returned Unknown; for B1 and B2 the same metrics on the same pairs | Next-action correctness, violations, mean rating per configuration |
| Pass | ≥ 95% correct; 100% source and status; 100% Stale | All four hold: 100% of requirements with an outcome and an explanation; accuracy ≥ 95%; false-Met ≤ 2%; 100% Unknown for non-Verified, expired and flagged requirements (the same criteria as FR-08) | ≥ 80%, 0 violations, mean ≥ 4/5 |

| Step | D advisor (DIP-92, AJ, Week 8) | E manual planning (sessions DIP-75, AJ, Week 7; comparison DIP-93, DM, Week 8) | AT-13 directions (not scheduled for PA2: FR-13 at a later stage) |
|---|---|---|---|
| Procedure | Run Pathly, B4 and B5 on the same 60 questions; answers anonymised and shuffled; two annotators mark each factual claim supported or unsupported and each citation valid or not; RAGAs faithfulness and context relevance on all answers, checked manually on a 10-answer sample | Each participant does tasks UT1–UT4 (below) for case X with Pathly and for case Y with official websites (B3), or the reverse; the order of conditions and the case–condition pairing are counterbalanced; informed agreement first; 20 min limit per condition; time per task, answers and errors recorded; SUS after the Pathly condition | Check that the label commit is older than the run; run the scorer on the 10 profiles; record the top three, scores and matched fields; check that listed programmes carry the selected direction tag; run B1 on the same profiles |
| Scoring | Correctness, citation precision, refusal accuracy, unsupported deadlines, UCR for each configuration; κ | Median time, completeness (%), errors per participant; SUS score; descriptive only, no significance claims | Share of profiles with the expected direction in the top three; share of recommendations with matched fields |
| Pass | Correctness ≥ 90%, refusals ≥ 90%, 0 unsupported deadlines and rules, UCR lower than B4 and B5 | Median time lower and median completeness higher with Pathly than with B3 for the same participants; errors not higher; SUS ≥ 70 | Reference direction in the top three for every profile (10/10; 5/5 if T9 is reduced); 100% with matched fields |

**User tasks of direction E** (the same four for case X and case Y). UT1: find all admission requirements of the given programme and the source of each. UT2: give each requirement one of the four outcomes: Met, Not met, Pending (planned but not taken yet) or Unknown (cannot be decided from Verified data). UT3: find the application deadline and list the steps with dates in a checklist. UT4: name the first action the applicant should take. Completeness = checklist items matching the reference / reference items; an error = a wrong outcome in UT2, a wrong date in UT3 or a wrong first action in UT4.

## 9.4b. Test levels

| Level | What is tested | Tool | State at tag pa2 |
|---|---|---|---|
| Unit | Matching rules, status transitions, freshness, roadmap ordering | pytest | Running (990 backend tests) |
| API and integration | Endpoints, role permissions, database constraints | pytest with PostgreSQL 16 | Running |
| End-to-end | Scenarios S1–S4 | Playwright | Planned (after the frontend is connected) |
| AI test sets | 20 onboarding dialogues (AT-02), 60 advisor questions (direction D) | Scripted runs, results logged | Planned (AT-02: DIP-46, Week 3; D: DIP-92, Week 8) |
| Security and usability | Route audit, secrets scan, user tasks UT1–UT4, SUS | pytest; checklist; observation | Route audit running; the rest planned |

## 9.5. Matching Engine Test Catalogue

> The IDs T1–T15 in this section are **test cases** of the matching engine (they appear in the test names, for example `test_t7_a_planned_exam_is_pending`). They are not the planned tasks of the [backlog](requirements/backlog.md) (YouTrack cards DIP-n; PA2 task numbers T3–T19 are mapped in [project-management/effort-estimate.md](project-management/effort-estimate.md), Section 6); the names were kept because the tests use them.

Unit test cases for the matching engine (`app/domain/matching/`), implemented one to one in `tests/backend/test_matching_catalogue.py`; the test names carry the case IDs. Unless a case says otherwise, the requirement is Verified from a Tier 1 source and inside its validity window, and the evaluation day is 10 December 2026.

| ID | Requirement | Applicant profile | Expected outcome | Also checked |
|---|---|---|---|---|
| T1 | GPA at least 3.0 | GPA 3.5 on a 4-point scale | Met | No conversion; the explanation names both numbers |
| T2 | GPA at least 3.0 | GPA 2.8 on a 4-point scale | Not met | "2.8 is below the required 3" |
| T3 | GPA at least 3.0 | GPA 4.2 on a 5-point scale | Met | Converted to 3.36; the conversion is named in the explanation |
| T4 | IELTS at least 6.5, every section at least 6.0 | IELTS 6.5, writing 5.5 | Not met | The low section is named |
| T5 | IELTS at least 7.0 | TOEFL iBT 95, no IELTS | Met | Through the concordance table (TOEFL 95 is IELTS 7.0) |
| T6 | IELTS at least 6.5 | IELTS planned, no score | Pending | |
| T7 | GRE required | GRE planned | Pending | |
| T8 | Degree one of bachelor, master | Bachelor | Met | |
| T9 | Work experience at least 2 years | 3 years outside a related field | Not met | Unrelated work counts as 0 years |
| T10 | GPA at least 3.0, stored as Verified but backed by a Tier 2 source | GPA 4.0 / 4 | Unknown | Effective status Unverified; the profile is not read |
| T11 | GPA at least 3.0, valid until 30 November 2026 | GPA 4.0 / 4 | Unknown | Effective status Stale; the explanation gives the expiry date |
| T12 | GPA requirement in Conflict | GPA 4.0 / 4 | Unknown | The explanation is the conflict note |
| T13 | GPA requirement Missing (no value stored) | GPA 4.0 / 4 | Unknown | |
| T14 | GPA at least 3.0 | No GPA | Unknown | The explanation says what to enter |
| T15 | A numeric requirement with a stored value of the wrong type (text, list, yes/no, object) | A complete profile | Unknown | No exception |

Boundary tests: a GPA exactly at the minimum and 0.01 below it, before and after conversion from 5- and 10-point scales; a GPA outside its scale; an inclusive upper limit; the last valid day of a record and the day after; IELTS overall and section scores at the minimum; TOEFL at the lowest score of the required IELTS band; IELTS against a TOEFL requirement at both ends of its range; a TOEFL score that is not on the table; work experience at the minimum.

Property tests:
- No combination of data that is not Verified gives Met. Eight variants (Unverified, Stale, Missing, Conflict, and stored as Verified with a Tier 2 source, a Tier 3 source, no source, or past its validity date) are combined with every kind, operator, a set of stored values including malformed ones, both language tests, with and without a section minimum, and four profiles; then 3,000 random profiles and requirements from a seeded generator. Every result is Unknown and the profile is not read.
- On Verified records, 3,000 random inputs never raise an exception and give one of the four outcomes; the generator reaches all four.
- A higher GPA, or a higher IELTS or TOEFL score, never turns Met into another outcome.
- Inside the validity window the outcome does not depend on the evaluation day.

Completion criterion: all cases pass and line coverage of `app/domain/matching/` is at least 90%, measured with pytest-cov.
