# Requirements traceability

> Consistent with the PA2 report *PA2_Medeubek_Dinara_Pathly_v12.docx* (Sections 1, 7 and 10.2). Status at tag `pa2` (commit `3668e82`). [check_traceability.py](check_traceability.py) checks that every requirement ID of [srs.md](srs.md) appears here and that every test file named here exists.

## 1. Requirement → acceptance test → automated tests

Acceptance tests AT-01–AT-13 belong to FR-01–FR-13 (AT-n tests FR-n). Their criteria are the acceptance criteria in [srs.md](srs.md); the evaluation directions A–E that measure them are in [../evaluation.md](../evaluation.md). A requirement without a test file has no automated test yet.

| Req. | Pr. | Acceptance test | Automated tests at tag pa2 | Status at tag pa2 |
|---|---|---|---|---|
| FR-01 | M | AT-01 | [test_auth](../../tests/backend/test_auth.py), [test_access_control](../../tests/backend/test_access_control.py) | **Done** |
| FR-02 | M | AT-02 | — | Planned (DIP-45, DIP-46; Weeks 2–3) |
| FR-03 | M | AT-03 | [test_profile_api](../../tests/backend/test_profile_api.py) | **Done** (API) |
| FR-04 | M | AT-04 | [test_programme_catalogue](../../tests/backend/test_programme_catalogue.py) | **Partial**: catalogue API with level, country and field filters done (PR #36); pilot data open (DIP-53, DIP-54, Weeks 2–3); direction tag not scheduled (FR-13 has no card) |
| FR-05 | M | AT-05 | [test_requirements_schema](../../tests/backend/test_requirements_schema.py) | **Done** |
| FR-06 | M | AT-06 | [test_admin_queue](../../tests/backend/test_admin_queue.py), [test_verification_service](../../tests/backend/test_verification_service.py) | **Done** |
| FR-07 | M | AT-07 | [test_freshness_job](../../tests/backend/test_freshness_job.py), [test_freshness_rules](../../tests/backend/test_freshness_rules.py) | **Done** (both conditions); the flag sets source_changed_at but keeps the status, see FR-08 |
| FR-08 | M | AT-08 | [test_matching_catalogue](../../tests/backend/test_matching_catalogue.py), [test_matching_engine](../../tests/backend/test_matching_engine.py), [test_matching_operators](../../tests/backend/test_matching_operators.py), [test_eligibility_endpoint](../../tests/backend/test_eligibility_endpoint.py), [test_eligibility_rules](../../tests/backend/test_eligibility_rules.py), [test_eligibility_summary](../../tests/backend/test_eligibility_summary.py) | **Partial**: matching, explanations and the eligibility endpoint are done and tested; Unverified, Stale, Missing and Conflict records and records without a Tier 1 source give Unknown. **Open:** at tag pa2 the engine does not read the changed-source flag, so a flagged record that is still Verified can give Met (and it is not listed in the administrator queue). T16 (Week 5; YouTrack card still to be created) makes it Unknown and adds a property test; full run of direction B in DIP-90 (Week 8) |
| FR-09 | M | AT-09 | [test_roadmap_generator](../../tests/backend/test_roadmap_generator.py) | **Partial**: generator done, endpoints DIP-41 (Week 2) |
| FR-10 | M | AT-10 | — | Planned (DIP-47, DIP-48, DIP-49, DIP-50; Weeks 3–5) |
| FR-11 | S | AT-11 | — | Planned (DIP-42) |
| FR-12 | S | AT-12 | — | Planned (DIP-43) |
| FR-13 | S | AT-13 | — | Later stage (after the MVP); AT-13 not scheduled for PA2; design done (Fig. 11) |
| NFR-01 | M | — | [test_auth](../../tests/backend/test_auth.py), [test_access_control](../../tests/backend/test_access_control.py); route audit: test_the_audit_sees_every_route_in_the_openapi_schema; the repository scan for keys is manual until CI (DIP-69) | **Done** |
| NFR-02 | M | — | — | Planned (DIP-52, Week 3); hosting check open |
| NFR-03 | M | — | — | Planned |
| NFR-04 | M | — | [test_eligibility_endpoint](../../tests/backend/test_eligibility_endpoint.py), [test_matching_engine](../../tests/backend/test_matching_engine.py); each result carries rule, applicant value, source and verification | **Done** (endpoint test) |
| NFR-05 | M | — | [test_freshness_job](../../tests/backend/test_freshness_job.py), [test_freshness_rules](../../tests/backend/test_freshness_rules.py); time-travel test | **Done** |
| NFR-06 | S | — | — | Not in the Weeks 2–10 plan (Should; DIP-73 outside the plan) |
| NFR-07 | S | — | — | Planned (DIP-75, Week 7; direction E) |
| NFR-08 | S | — | the whole suite: 990 tests; no CI workflow yet (DIP-69) | Partial: 990 tests, 98% coverage; CI is DIP-69 (Week 3) |
| NFR-09 | S | — | — | Partly planned: error handling DIP-51 (Week 2); fault-injection tests DIP-74 outside the plan (Should) |

Tests of the proof of concept (FR-08) and how to run them: [../prototype/proof-of-concept.md](../prototype/proof-of-concept.md). Evaluation directions per requirement: A (FR-05, FR-07), B (FR-08), C (FR-09), D (FR-10, NFR-03), E (RQ2, NFR-07); AT-13 (FR-13).

## 2. National requirement → system requirement

| NAT | Source | Mapped to |
|---|---|---|
| NAT-01 | Law No. 94-V “On Personal Data and Their Protection”, Art. 7–8 [3] | NFR-02; consent screen (no YouTrack card yet) |
| NAT-02 | Law No. 94-V, Art. 12(2) [3] | NFR-02; synthetic data until hosting in Kazakhstan (R07) |
| NAT-03 | Law No. 94-V, Art. 22 [3] | NFR-01 |
| NAT-04 | Law No. 94-V, Art. 18 and 24 [3] | NFR-02; account deletion (DIP-52) |
| NAT-05 | Law No. 230-VIII “On Artificial Intelligence” (17 Nov 2025, in force 18 Jan 2026), Art. 7 and 21 [8] | Before onboarding the user is told that an AI system extracts the profile and may choose manual entry (FR-02); every advisor answer carries the label “AI answer based on verified records” with its sources (FR-10, NFR-03); the FR-13 ranking is labelled as a suggestion; eligibility is decided by rules, not by AI, and explained (NFR-04); checked in the S1 and S3 end-to-end tests |
| NAT-06 | ST RK ISO/IEC 27001-2015 (national adoption of ISO/IEC 27001) [9] | NFR-01 security checklist |
| NAT-07 | Law No. 151-I “On Languages in the Republic of Kazakhstan” [10] | Interface and advisor language of FR-02, FR-10: Russian and English in the MVP, Kazakh prepared (known limitation, diploma text Table 21) |
| NAT-08 | Bolashak selection rules, Government Decree No. 573 (11 Jun 2008, as amended) [11]; admission rules, MES Order No. 600 (31 Oct 2018, as amended) [12] | FR-05, FR-07; requirement kinds in the matching engine |

## 3. Requirement → pull request → deliverable (Section 10.2)

| Req. | Pull requests (author) | Deliverable in the repository | Verification | Status |
|---|---|---|---|---|
| FR-01, NFR-01 | #28, #29 (DM) | app/routers/auth.py, admin.py; repositories/users.py | test_auth, test_access_control | Done |
| FR-03 | #37 (AJ, reviewed by DM) | app/routers/profile.py; repositories/profiles.py | test_profile_api | Done |
| FR-04 | #35, #36 (DM) | app/routers/catalogue.py; services/catalogue.py; repositories/programmes.py | test_admin_catalogue, test_programme_catalogue | Partial |
| FR-05 | #30 (DM); migrations #25, #26 (AJ) | app/domain/records.py; db/migrations | test_domain_records, test_requirements_schema | Done |
| FR-06 | #34 (DM); #31 (AJ) | repositories/verification_queue.py; verification service | test_admin_queue, test_verification_service | Done |
| FR-07, NFR-05 | #32, #33 (AJ, reviewed by DM) | app/domain/freshness.py; source snapshots | test_freshness_job, test_freshness_rules | Done |
| FR-08, NFR-04 | #38, #40 (DM); #39 tests (AJ); T16 open | app/domain/matching/*; routers/applications.py | 288 tests (Section 5) | Partial (flagged records: T16) |
| FR-09 | #41 (AJ, reviewed by DM) | app/domain/roadmap.py | test_roadmap_generator | Partial |
| FR-10, NFR-03, NFR-09 | DIP-47–DIP-49 (DM), DIP-50, DIP-92 (AJ) | retriever, validator, advisor endpoint, 60-question set | AT-10, direction D | Planned (Weeks 3–8) |
| FR-13 | none (later stage) | docs/prototype/fr13-directions.html; recommender at a later stage | AT-13 | Design done; implementation at a later stage |
| Evidence, evaluation design | #12, #13, #16, #17 (DM) | docs/proposal.md, evidence.md, interview_records_e3_e4.md, evaluation.md | Supervisor review | Done |

Paths in the deliverable column are relative to `src/backend/` unless they start with `docs/`. Pull request pages: `https://github.com/Arthurmyn/Pathly/pull/<n>`.
