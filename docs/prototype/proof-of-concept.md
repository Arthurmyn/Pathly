# Proof of concept: eligibility matching engine

> Consistent with the PA2 report *PA2_Medeubek_Dinara_Pathly_v12.docx* (Section 5) and with [ADR-0002](../decisions/ADR-0002-deterministic-eligibility-matching-engine.md). State of tag `pa2` (commit `3668e82`).

**Status of FR-08: Partial.** The engine, the explanations and the endpoint work and are tested; records flagged for a changed source are not handled yet (Section 5, task T16).

## 1. Why this component

The riskiest part of Pathly is reporting a requirement as **Met** when it is not, or when the data behind it is unverified or outdated (risk R01, impact 5, [risk register](../project-management/risk-register.md)). The proof of concept is therefore the rule-based matching engine and the eligibility endpoint (PR #38, #40). It has to:

- express the requirement kinds of the pilot (`degree_required`, `gpa_min`, `language_min`, `exam_required`, `work_experience_min`, `documents_ready`);
- convert grading scales (4-, 5- and 10-point GPA) and language tests (IELTS and TOEFL iBT);
- return one of the four outcomes **Met, Not met, Pending, Unknown** with a rule, the applicant's value, the source and the verification date (NFR-04);
- never return Met or Not met for a record that is not Verified from a Tier 1 source inside its validity window (FR-08, NFR-05).

| Path | Content |
|---|---|
| [src/backend/app/domain/matching/](../../src/backend/app/domain/matching/) | Engine: status check → profile value → normalisation → operator → explanation; gap summary |
| [src/backend/app/routers/applications.py](../../src/backend/app/routers/applications.py) | `GET /applications/{id}/eligibility` |
| [tests/backend/](../../tests/backend/) | The tests listed in Section 3 |
| [docs/evaluation.md](../evaluation.md), Section 9.5 | Test catalogue (cases T1–T15; not task IDs), boundary and property tests, implemented one to one in `test_matching_catalogue.py` |

## 2. How to run

```
pip install -e "src/backend[dev]"
# database tests need PostgreSQL 16; for example: docker compose up -d db
export TEST_DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/DBNAME

# proof of concept only (matching engine and eligibility endpoint)
python -m pytest tests/backend/test_matching_*.py tests/backend/test_eligibility_*.py \
  --cov=src/backend/app/domain/matching --cov-report=term

# whole backend suite
python -m pytest tests/backend --cov=src/backend/app --cov-report=term
```

Without `TEST_DATABASE_URL` the database tests are skipped (not failed), so the counts below need a database. pytest-cov measures line coverage.

## 3. Results

Re-run on 16 Dec 2026 with exactly the two commands of Section 2, against the code of commit `3668e82` (tag `pa2`); the unedited console output is in [poc-test-run.txt](poc-test-run.txt). The numbers equal those of the PA2 report (measured on 15 Dec 2026).

| Test file | Tests | What it checks |
|---|---|---|
| [test_matching_operators.py](../../tests/backend/test_matching_operators.py) | 95 | Operators, units and edge values for each requirement kind |
| [test_matching_engine.py](../../tests/backend/test_matching_engine.py) | 54 | Evaluation order: status before profile; Met, Not met, Pending, Unknown |
| [test_matching_catalogue.py](../../tests/backend/test_matching_catalogue.py) | 61 | Catalogue T1–T15, GPA scales, IELTS and TOEFL, boundary tests, randomised property tests with a fixed seed |
| [test_eligibility_rules.py](../../tests/backend/test_eligibility_rules.py), [test_eligibility_summary.py](../../tests/backend/test_eligibility_summary.py) | 19 + 45 | Rules and gap summary used by the endpoint |
| [test_eligibility_endpoint.py](../../tests/backend/test_eligibility_endpoint.py) | 14 | The endpoint on PostgreSQL 16, roles and output format |
| **Proof of concept** | **288 passed** | Line coverage of `app/domain/matching`: **98%** (447 statements, 8 not run) |
| Whole backend suite (`tests/backend`) | **990 passed** | Line coverage of `src/backend/app`: **98%** (2,451 statements, 48 not run) |

A real response of the endpoint with all four outcomes, produced by the code at this commit, is in [api-examples.md](api-examples.md), Section 4.

## 4. What the proof of concept shows

- Non-Verified data cannot give Met: a property test combines eight non-Verified variants (Unverified, Stale, Missing, Conflict, and Verified with a Tier 2, Tier 3 or no source, or past its validity date) with every kind and operator, then 3,000 random requirement and profile pairs; every result is Unknown and the profile is not read.
- On Verified data 3,000 random inputs never raise an exception and give one of the four outcomes.
- Scale conversion and IELTS/TOEFL concordance work at the boundaries listed in [docs/evaluation.md](../evaluation.md), Section 9.5.

## 5. Limitations that remain

- **Changed-source flag (FR-08, T16).** When the daily freshness job finds that a source page changed, it sets `source_changed_at` but keeps the status Verified. At this commit the matching engine does not read the flag, so a flagged Verified record can still give Met. The administrator queue also lists only records whose effective status is not Verified, so a flagged Verified record does **not** appear there (`app/repositories/verification_queue.py`, `items`). Both are shown with real output in [api-examples.md](api-examples.md), Section 4a. T16 (Week 5; its YouTrack card is still to be created) makes flagged records Unknown and extends the property test to them; until then, flagged records must be found by the administrators through the `source_changed` field and re-verified before any evaluation run.
- **Input validation.** The administrator API accepts a non-string value for `exam_required` with the `eq` operator (for example `true`), which the engine then compares as an exam name; such a requirement gives Not met instead of a validation error. Found while generating the API examples; to be fixed together with the pilot data entry (T7).
- Requirement texts that do not fit the six kinds are found only while the pilot data are entered (DIP-53, DIP-54, Weeks 2–3).
- The proof of concept does not cover AI grounding; that is ADR-0003 (DIP-47–DIP-50).
