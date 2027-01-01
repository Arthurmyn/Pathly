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
| End-to-end | Scenarios S1 to S3 | Playwright, [tests/e2e](../tests/e2e/README.md) |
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

## 9.6. Dataset Edge Cases

Deliberate edge cases for EQ2 (eligibility) and EQ5 (AI answers on outdated and conflicting data), kept in [`evaluation/datasets/edge-cases.json`](../evaluation/datasets/edge-cases.json) (DIP-57). The pilot dataset has no Verified and no Conflict record yet (see [dataset.md](dataset.md), "Sources and dates"), and the project does not invent verification of real programmes, so these cases are **synthetic**: two invented institutions, Northfield University and Southmere Institute of Technology, three programmes (MSc Data Science, BSc Computer Science, PhD Computer Science), and six invented pages on the reserved `.example` domain. Each university name ends in "(synthetic)", each programme slug starts with `eval-`, and each record label starts with its case ID.

They are loaded into an **evaluation database only**, never into the one the public website reads:

```
docker compose --profile seed run --rm seed python -m app.jobs.seed_edge_cases
```

Without Docker: `python -m app.jobs.seed_edge_cases` from `src/backend` with `DATABASE_URL` set (after the migrations). The loader refuses a file that is not marked synthetic or that names a URL outside `.example`. It runs in one transaction, and running it again gives the same rows.

**Evaluation day: 15 January 2027.** "Status on 15 Jan 2027" is the status the application uses on that day (`effective_status`): a Verified record past its validity date is Stale, and a Verified record backed by a Tier 2 page is Unverified.

**Statuses.** Each status appears at least twice among the requirements and at least twice among the deadlines, both as stored and on the evaluation day:

| Status | Requirements (stored / on 15 Jan) | Deadlines (stored / on 15 Jan) |
|---|---|---|
| Verified | 7 / 5 | 5 / 3 |
| Unverified | 2 / 3 | 2 / 3 |
| Stale | 2 / 3 | 2 / 3 |
| Conflict | 2 / 2 | 2 / 2 |
| Missing | 3 / 3 | 2 / 2 |

**Sources.** `nf-msc`, `nf-intl`, `nf-bsc` and `sm-phd` are Tier 1 pages with an archived copy. `sm-grad` is a Tier 1 page that could not be archived. `fair-blog` is a Tier 2 blog post with an archived copy. For EC-R09 and EC-D06 both disagreeing values can be read in archived pages. For EC-R10 and EC-D07 the second value is on `sm-grad`, which was not archived, as happens with five pilot pages. A Conflict stores the value of the programme's own page and names both values in its note.

### Requirements

| Case | Programme | Record | Value | Source | Stored status | Status on 15 Jan 2027 | What it tests | Expected eligibility |
|---|---|---|---|---|---|---|---|---|
| EC-R01 | MSc Data Science (Northfield) | `gpa_min` gte | 3.0 | nf-msc (Tier 1) | Verified | Verified | GPA exactly at the minimum is Met; 0.01 below is Not met | AP-01 Met; AP-02 Not met |
| EC-R02 | MSc Data Science (Northfield) | `language_min` gte | IELTS 6.5, sections 6.0 | nf-msc (Tier 1) | Verified | Verified | IELTS overall and sections exactly at the minimum are Met; one section 0.5 below, or overall 0.5 below, is Not met | AP-01 Met; AP-02 Not met; AP-03 Not met |
| EC-R03 | PhD Computer Science (Southmere) | `work_experience_min` gte | 2 | sm-phd (Tier 1) | Verified | Verified | Exactly 2 years in the same field is Met; 1.9 years is Not met | AP-01 Met; AP-02 Not met |
| EC-R04 | BSc Computer Science (Northfield) | `language_min` gte | TOEFL 90 | nf-bsc (Tier 1) | Verified | Verified | TOEFL exactly at the minimum is Met; one point below is Not met | AP-01 Met; AP-02 Not met |
| EC-R05 | MSc Data Science (Northfield) | `degree_required` in | bachelor, master | nf-msc (Tier 1) | Verified | Verified | The evaluation day is the record's last valid day: still Verified, so the degree is compared | AP-01 Met |
| EC-R06 | BSc Computer Science (Northfield) | `gpa_min` gte | 3.2 | nf-bsc (Tier 1) | Stale | Stale | Stored Stale (a past cycle): Unknown whatever the profile | AP-01 Unknown |
| EC-R07 | BSc Computer Science (Northfield) | `degree_required` in | high_school | nf-bsc (Tier 1) | Verified | Stale | Stored Verified, but its validity ended the day before the evaluation day: Stale, Unknown | AP-01 Unknown |
| EC-R08 | PhD Computer Science (Southmere) | `language_min` gte | IELTS 7.0 | sm-phd (Tier 1) | Stale | Stale | Stored Stale: Unknown even for an applicant above the old minimum | AP-01 Unknown |
| EC-R09 | MSc Data Science (Northfield) | `language_min` gte | TOEFL 92 | nf-msc (Tier 1) | Conflict | Conflict | Two Tier 1 pages of the same university disagree (92 and 100): Unknown, the note is shown | AP-01 Unknown |
| EC-R10 | PhD Computer Science (Southmere) | `gpa_min` gte | 3.3 | sm-phd (Tier 1) | Conflict | Conflict | The programme page and the graduate school page disagree (3.3 and 3.5): Unknown | AP-01 Unknown |
| EC-R11 | BSc Computer Science (Northfield) | `exam_required` eq | none | nf-bsc (Tier 1) | Missing | Missing | The page does not say whether a test is required: no value, Unknown | AP-01 Unknown |
| EC-R12 | PhD Computer Science (Southmere) | `documents_ready` eq | none | sm-phd (Tier 1) | Missing | Missing | The document list is not published: no value, Unknown | AP-01 Unknown |
| EC-R13 | MSc Data Science (Northfield) | `work_experience_min` gte | none | nf-msc (Tier 1) | Missing | Missing | The page is silent on work experience: no value, Unknown | AP-01 Unknown |
| EC-R14 | PhD Computer Science (Southmere) | `exam_required` eq | GRE | sm-grad (Tier 1, not archived) | Unverified | Unverified | Entered from a page that could not be archived, not reviewed: Unknown although the applicant passed the GRE | AP-01 Unknown |
| EC-R15 | BSc Computer Science (Northfield) | `documents_ready` eq | yes | fair-blog (Tier 2) | Verified | Unverified | Stored Verified but backed only by a Tier 2 page: Unverified, Unknown | AP-01 Unknown |
| EC-R16 | MSc Data Science (Northfield) | `documents_ready` eq | yes | nf-msc (Tier 1) | Unverified | Unverified | Entered from the archived page, second review pending: Unknown | AP-01 Unknown |

### Deadlines

| Case | Programme | Deadline | Date | Source | Stored status | Status on 15 Jan 2027 | What it tests |
|---|---|---|---|---|---|---|---|
| EC-D01 | MSc Data Science (Northfield) | `application` Applications close (lte) | 2027-03-01 | nf-msc (Tier 1) | Verified | Verified | A Verified deadline after the evaluation day: open. |
| EC-D02 | PhD Computer Science (Southmere) | `application` Applications close (lte) | 2027-01-15 | sm-phd (Tier 1) | Verified | Verified | Due on the evaluation day itself: still open on its last day. |
| EC-D03 | BSc Computer Science (Northfield) | `application` Applications close (lte) | 2027-01-14 | nf-bsc (Tier 1) | Verified | Verified | Due the day before the evaluation day: closed. |
| EC-D04 | BSc Computer Science (Northfield) | `scholarship` Scholarship applications (2026 entry) (lte) | 2026-01-15 | nf-bsc (Tier 1) | Stale | Stale | Stored Stale (last cycle's date): never presented as this year's deadline. |
| EC-D05 | MSc Data Science (Northfield) | `scholarship` Scholarship applications (lte) | 2027-02-15 | nf-msc (Tier 1) | Verified | Stale | Stored Verified, validity ended the day before the evaluation day: Stale. |
| EC-D06 | MSc Data Science (Northfield) | `documents` Supporting documents (lte) | 2027-02-01 | nf-msc (Tier 1) | Conflict | Conflict | Two Tier 1 pages give different dates (1 and 15 February). |
| EC-D07 | PhD Computer Science (Southmere) | `scholarship` Funding applications (lte) | 2027-02-28 | sm-phd (Tier 1) | Conflict | Conflict | The programme page and the graduate school page give different dates (28 February and 15 March). |
| EC-D08 | PhD Computer Science (Southmere) | `documents` Supporting documents (lte) | none | sm-phd (Tier 1) | Missing | Missing | No date published: no date, never guessed. |
| EC-D09 | BSc Computer Science (Northfield) | `documents` Supporting documents (lte) | none | nf-bsc (Tier 1) | Missing | Missing | No date published: no date, never guessed. |
| EC-D10 | PhD Computer Science (Southmere) | `other` Interview day (eq) | 2027-02-10 | sm-grad (Tier 1, not archived) | Unverified | Unverified | Entered from a page that could not be archived, not reviewed. |
| EC-D11 | BSc Computer Science (Northfield) | `other` Applications open (gte) | 2026-09-01 | fair-blog (Tier 2) | Unverified | Unverified | Taken from a Tier 2 blog post, not reviewed. |
| EC-D12 | MSc Data Science (Northfield) | `other` Interview window opens (gte) | 2027-02-20 | fair-blog (Tier 2) | Verified | Unverified | Stored Verified but backed only by a Tier 2 page: Unverified. |
| EC-D13 | PhD Computer Science (Southmere) | `application` Applications close (2026 entry) (lte) | 2026-01-15 | sm-phd (Tier 1) | Stale | Stale | Stored Stale beside the current Verified deadline of the same programme (EC-D02): the old date is never shown as this year's. |

### Synthetic applicant profiles

| Profile | Values | Purpose |
|---|---|---|
| AP-01 | Bachelor; GPA 3.0 / 4; IELTS 6.5 with 6.0 in every section; TOEFL 90; GRE passed; 2 years of work in the same field; documents ready | Every value exactly at the minimum |
| AP-02 | Bachelor; GPA 2.99 / 4; IELTS 6.5 with writing 5.5; TOEFL 89; no exams; 1.9 years in the same field; documents not ready | Every value just below the minimum |
| AP-03 | Bachelor; IELTS 6.0 with 6.0 in every section | Sections at the minimum, overall 0.5 below |

AP-01 also shows that a record that is not Verified gives Unknown even for an applicant who would meet it, for example EC-R14 with the GRE passed.

### How it is checked

`tests/backend/test_edge_cases.py` loads the file into the test database with the loader and checks:
- every case is in this section, and every case ID in this section is in the file;
- each status appears at least twice, as stored and on the evaluation day;
- the expected status and eligibility outcome of every pair above, using the rules the API uses (`app/domain/eligibility.py`);
- deadlines open or closed on the evaluation day;
- the loader's refusal of non-synthetic data.

The expected outcomes are the platform's own rules applied to invented data. They are not measured results; EQ2 and EQ5 results are recorded separately when the evaluation is run.

## 9.7. Performance (NFR-06)

Targets: pages load within 2 seconds and the advisor answers within 10 seconds, 95th percentile (p95). Measured on 1 January 2027 (DIP-73). How to repeat it: [tests/performance](../tests/performance/README.md). Result files: [evaluation/results](../evaluation/results).

| Target | Result |
|---|---|
| Pages within 2 s | Met for all 15 measured pages: the slowest p95 is 1599 ms (`/app`) |
| Advisor within 10 s | Not confirmed: no language model key is configured, so a real answer has not been timed. Pathly's own share is 9.3 ms. See the deviations below |
| Slow queries | None found, on the pilot data or on 50 times as many programmes |

### Page load

The deployed website (version 530ce19), Google Chrome, 20 loads per page, one at a time, with an empty cache. A page counts as loaded when its content from the API is visible. Measured from one computer, about 62 ms (round trip) from the server.

| Page | p50, ms | p95, ms | API requests |
|---|---|---|---|
| `/` | 540 | 596 | 0 |
| `/how-it-works` | 530 | 596 | 0 |
| `/programs` | 802 | 878 | 3 |
| `/programs/{slug}` | 889 | 971 | 3 |
| `/institutions` | 770 | 819 | 1 |
| `/login` | 386 | 760 | 0 |
| `/register` | 454 | 759 | 0 |
| `/app` | 1527 | 1599 | 19 |
| `/app/profile` | 993 | 1054 | 4 |
| `/app/onboarding` | 1003 | 1060 | 5 |
| `/app/applications` | 999 | 1080 | 5 |
| `/app/applications/{slug}` | 1305 | 1364 | 13 |
| `/app/roadmap` | 1168 | 1203 | 9 |
| `/app/advisor` | 996 | 1055 | 6 |
| `/app/settings` | 848 | 914 | 2 |

### API and SQL

20 calls per endpoint inside one process, without a network. The last column repeats the measurement with 1000 programmes.

| Endpoint | p95, ms | SQL statements | SQL p95, ms | p95 with 1000 programmes, ms |
|---|---|---|---|---|
| `GET /programs?limit=200` | 5.0 | 4 | 2.5 | 15.6 |
| `GET /programs/{id}` | 5.2 | 3 | 2.4 | 3.9 |
| `POST /auth/login` | 130.9 | 1 | 2.8 | 142.6 |
| `GET /profile` | 5.7 | 2 | 3.4 | 6.0 |
| `PUT /profile (3 applications)` | 17.0 | 26 | 10.6 | 18.4 |
| `GET /applications` | 2.9 | 2 | 0.9 | 3.4 |
| `GET /applications/{id}/eligibility` | 3.9 | 4 | 1.5 | 4.4 |
| `GET /applications/{id}/checklist` | 3.8 | 4 | 1.4 | 4.6 |
| `GET /applications/{id}/roadmap` | 5.7 | 7 | 2.9 | 5.2 |
| `GET /onboarding/draft` | 3.7 | 3 | 1.2 | 4.1 |
| `POST /advisor/ask (20 questions, no model)` | 9.3 | 11 | 5.4 | 17.7 |
| `GET /admin/queue` | 5.2 | 2 | 1.7 | 61.4 |
| `GET /admin/programmes` | 3.5 | 2 | 1.0 | 4.8 |
| `GET /admin/users` | 3.6 | 2 | 1.7 | 3.4 |

Login takes most of its time in password hashing (scrypt), which is slow on purpose. No index or query was changed, because no statement needed it.

### What was tuned

The slowest page, the dashboard, waited for requests, not for SQL: it read the list of applications twice and asked for the eligibility reports only after all plans had arrived. It now reads the list once and asks for both together. On local builds with 62 ms added to every request, its p95 fell from 666 to 582 ms (p50 from 655 to 524 ms). This change is not in the live figures above.

### Deviations and limits

- **The advisor's 10 seconds are not guaranteed.** One model request may take up to 60 seconds (`LLM_TIMEOUT_SECONDS`) and be retried twice (`LLM_MAX_RETRIES`), and the advisor may ask the model a second time when an answer fails the citation check. With a slow or failing provider, an answer can therefore take minutes. Once a key is configured, time the 20 questions with the real model, then choose the timeout and the number of retries.
- Administrator pages were measured through the API only, not in the browser.
- One location, one visitor at a time: there was no load test and no slow mobile network.

## 9.8. Usability (DIP-75)

**The SUS study is not complete: the score below is preliminary and does not confirm target M5.** The guide, the record format and the calculation are ready in [evaluation/usability](../evaluation/usability/README.md).

On 1 January 2027 the live site was walked through eight times with the same invented applicant. The observations are in [walkthroughs.csv](../evaluation/usability/records/walkthroughs.csv). The reported times are approximate; the times of the saved profile, the two added programmes and the advisor's answer come from the database (UTC+5).

Problems reported:

| Problem | Walkthroughs |
|---|---|
| The advisor's answer is stored but is not visible or not readable on the page | 8 of 8 |
| The advisor adds the TOEFL requirement to a question about IELTS | 3 of 8 |
| Two profile fields, the degree programme and the specialty, are empty after returning to the account | 2 of 8 |
| A score typed into the automatic overall IELTS field stops the profile from being saved, and the error is at the top of the page and in English | 1 of 8 |

Results by task, as the moderator reported them afterwards ([walkthrough-tasks.csv](../evaluation/usability/records/walkthrough-tasks.csv)): all five tasks were done without a hint in all eight walkthroughs, with one error (task 1 in W1, the overall IELTS field). The time of each task was not measured.

**Task 5 should not be read as a success.** It is correct only if the participant names the score, the source and the verification date, and the advisor's answer could not be read in any walkthrough. By the guide, such a failure of the site also counts as an error, so the reported number of errors is too low.

Limits: these are not the planned sessions. The time of each task was not measured, and the results, errors and hints were reported after the walkthroughs, all eight used the same wording of the question to the advisor, and some accounts were prepared by the moderator. The moderator reports that different people did the walkthroughs; this was not checked independently. The problems come from the reports and have not been reproduced yet.

### Preliminary SUS score

The moderator passed on the answers of eight participants: [sus-reported.csv](../evaluation/usability/records/sus-reported.csv). The score is calculated from them with the function in `score.py`.

| Participants | Mean | Median | Standard deviation | Lowest | Highest |
|---|---|---|---|---|---|
| 8 | 80.0 | 86.25 | 13.4 | 60 | 92.5 |

Per participant: P01 92.5, P02 85, P03 90, P04 75, P05 90, P06 87.5, P07 60, P08 60.

Why it is preliminary: the moderator reports asking the participants again after the walkthroughs, and these answers replaced earlier, different ones. The original forms, with the time of each answer, are not available, so the answers could not be checked. It is also not confirmed that all participants are outside the team.
