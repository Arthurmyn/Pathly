# Defect register and known limitations (DIP-76)

Status on 1 January 2027, version `ba59736`. Scenarios S1 to S3 are those of [tests/e2e](../tests/e2e/README.md): S1 a new applicant creates a profile in the chat, S2 eligibility and roadmap, S3 the advisor.

## Where the findings come from

| Source | State | Findings |
|---|---|---|
| Eight walkthroughs of the live site (DIP-75, [section 9.8](evaluation.md#98-usability-dip-75)) | Done on 1 January 2027; reported by the moderator, not reproduced independently | Four problems, U-1 to U-4 below. The planned sessions with measured times are not held. |
| Testing (DIP-70 to DIP-74) | Done | Fixed in those tasks: a failed commit answered 200 (DIP-74), `inf` and NUL values gave a 500 (DIP-74), secrets and ports (DIP-72), pages over budget (DIP-73). |
| Security review (DIP-72) | Done | Open points O-1 to O-6 in [security-checklist.md](security-checklist.md). |
| Accessibility (DIP-66) | Automated part done | The manual checks in [accessibility-checklist.md](accessibility-checklist.md) are not ticked. |
| Performance (DIP-73) | Done | Advisor time with a real model not measured. |

## Triage rules
- **Blocker:** a person cannot finish S1, S2 or S3, or sees a wrong eligibility result, or loses data. Fixed before the task is closed.
- **Major:** the scenario can be finished but with a detour or a confusing message. Fixed if it is small; otherwise a known limitation.
- **Minor:** cosmetic or rare. Known limitation.

## Register

| ID | Finding | Class | Blocks S1 to S3? | Decision |
|---|---|---|---|---|
| U-1 | The advisor's answer is stored but not readable on the page (8 of 8 walkthroughs) | Blocker | Yes, S3 | **Fixed.** The conversation area had a fixed frame and shrank to about 125 px on a laptop window (measured at 1280 x 620). It is now at least 16 rem high, and a new answer is scrolled to its first line. Regression test: `S3: the answer can be read in a small laptop window`. |
| U-2 | The advisor adds the TOEFL requirement to a question about IELTS (3 of 8) | Major | No, but the answer is not what was asked | **Fixed.** Passages about a language test the question does not name are no longer sent to the model (`narrow_to_named_tests`). A question naming both tests, or none, is unchanged. Tests in `test_advisor.py`. |
| U-3 | After signing in again, the degree programme and the speciality are empty (2 of 8) | Major | No: matching does not use them | **Known limitation, made visible.** The API has no fields for them, so they live only in the browser (see the profile page note). The form now says so under both fields. Storing them on the server needs a migration and is a new task. |
| U-4 | A score typed into the overall IELTS field stops the profile from being saved; the error is at the top and in English (1 of 8) | Major | S1 in the form path | **Fixed for the likely cause.** The form accepted values the API refuses, such as 6.7: it now checks the step (0.5 for IELTS, whole numbers for TOEFL) at the field, in the page's language. The exact input was not reproduced, because the report does not give it. |
| D-1 | Failed database commit answered 200 and lost data | Blocker | Yes | Fixed in DIP-74 |
| D-2 | A model answer with `1e999` or a NUL byte gave a 500 | Major | S1 | Fixed in DIP-74 |
| D-3 | A failed extraction leaves an empty open draft | Minor | No | Known limitation |
| D-4 | Advisor 10-second target not timed with a real model | Major | No | Known limitation until a timed run with a model key |
| D-5 | Manual accessibility checks are not done | Major | Unknown | Known limitation; run the checklist before release |
| D-6 | No Content-Security-Policy; token in `sessionStorage` (O-1, O-2) | Medium | No | Known limitation, see the security checklist |
| D-7 | Rate limits per worker; public `/docs` (O-3, O-4) | Low | No | Known limitation |
| D-8 | Source checker DNS race; container changes not run in Docker (O-5, O-6) | Low | No | Known limitation |
| D-9 | Task 5 of the walkthroughs is counted as done although nobody could read the answer | Note | - | Reported in section 9.8; repeat the measurement on the fixed site |

## Evidence that S1 to S3 are not blocked
`npm run e2e` (real API, PostgreSQL 16, Chrome, scripted language model): S1, S2, S3 and the new small-window check, **4 passed**. The backend and frontend suites cover the other fixes. This does not replace the planned sessions: the scripted model does not show how a real model answers, and the fixes for U-1 and U-4 have not been tried by people yet.

## Closing condition
No known defect blocks S1 to S3. Repeat the walkthrough on the fixed site to confirm U-1, U-2 and U-4 with people, and add anything new to this table.
