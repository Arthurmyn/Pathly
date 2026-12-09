# 9. Verification and Evaluation Plan

## 9.1. Baseline Solutions

| Component | Baseline for Comparison |
|---|---|
| Recommendations and eligibility | B1: Keyword filter by degree, country, and field (typical search portal); B2: Manual determination by participants using official websites |
| Planning | B3: Traditional manual process using official websites without the platform |
| AI advisor | B4: The same LLM without retrieval; B5: Retrieval without status filtering and citation validation |

## 9.2. Evaluation Questions, Metrics, and Success Criteria

| ID | Questions and Metrics | Metrics | Baseline | Success Criterion |
|---|---|---|---|---|
| EQ1 | Are programme recommendations relevant? Evaluate recommendations using labelled applicant profiles. | Precision@5, Recall@5, nDCG@5 | B1, random order | Precision@5 >= 80% |
| EQ2 | Is eligibility matching correct? Test against manually verified admission requirements and edge cases. | Accuracy, macro-F1, false Met rate | Rule-based baseline | Accuracy >= 95%; false Met rate <= 2%; unverified data marked Unknown |
| EQ3 | Are roadmaps useful? Ask experts and applicants to evaluate task order and usefulness. | Expert rating, user agreement, next-action correctness | Manual roadmap | Mean expert rating >= 4/5; next-action correctness >= 80% |
| EQ4 | Does the platform improve the admission-planning process? Compare platform-assisted and manual planning. | Completion time, checklist completeness, error count | Manual planning | Reduced completion time and improved completeness |
| EQ5 | Are AI answers reliable and supported by sources? Test answerable, unanswerable, outdated, and conflicting-data questions. | Answer correctness, citation precision, refusal accuracy | LLM without verified retrieval | Correctness >= 90%; refusal accuracy >= 90%; no unsupported deadlines presented as facts |

## 9.3. Testing Plan

| Level | What Is Tested | Tool |
|---|---|---|
| Unit | Matching rules, status transitions, roadmap ordering | pytest |
| API and integration | Endpoints, role permissions, database constraints | pytest with a test database |
| End-to-end | Scenarios S1 to S3 | Playwright |
| AI evaluation | Agreed AI evaluation set, citation validation, refusal behaviour | Scripted run, results logged |
| Security and usability | Access by the wrong role, secrets scan, five core tasks, and SUS questionnaire | Checklist; observation |

## 9.4. Measurement Conditions

Evaluation will use a pilot dataset of verified programmes (target: 20 programmes across Bachelor's, Master's, and PhD levels), synthetic applicant profiles for automated tests, and at least eight volunteer participants for M4 to M6 who are not members of the project team.

Participants and results will be recorded without storing personal data. Both team members will run the same protocol, and results will be stored in the repository's evaluation folder.

The evaluation will compare Pathly against the defined baselines using the metrics and success criteria specified above.

## 9.5. Matching Engine Test Catalogue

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
