# Software Requirements Specification (SRS)

> Consistent with the PA2 report *PA2_Medeubek_Dinara_Pathly_v12.docx* (Sections 1 and 2). Implementation status is the state of the repository at tag `pa2` (commit `3668e82`), not the diploma text. "Section N" in the text below refers to the PA2 report; repository files are linked.

**Status legend.** Done = implemented and covered by automated tests at tag `pa2`; Partial = part implemented, the rest planned (named); Planned = not implemented; Design done = design artefact only (no code). Priorities: M = Must, S = Should.

Stakeholders: applicants (primary users), administrators (the team, who verify data), supervisor and committee, owners of official sources. Requirements trace to evidence E1–E11 (E4 and E6 withdrawn, Section 11.1) and change log RC1–RC11 ([docs/evidence.md](../evidence.md)) and to objectives O1–O8 of the diploma text. One vocabulary is used in every section, requirement, API and mockup: **eligibility outcomes** Met, Not met, Pending, Unknown; **data statuses** Verified, Unverified, Stale, Missing, Conflict. Only a Verified record with a Tier 1 source inside its validity window can give Met or Not met. Pending is the outcome of a Verified requirement that the applicant has planned but not yet taken (for example an exam); it is implemented in the matching engine (PR #38) and is never counted as Met.

**Catalogue terms.** A **speciality** is a field of study from the Bolashak 2026 priority list (for example 1.1 Big-data analytics); it groups programmes and has no requirements. An **institution** is a university or organisation from the Bolashak recommended list (489 in the MVP). A **programme** is a specific degree programme of one institution (for example an MSc in Data Science) and is the only object that has requirements, deadlines, sources and statuses; eligibility is always computed for a programme. An **academic direction** (FR-13) is Pathly’s own grouping used for recommendation; each pilot programme has one direction tag.

## 1. Functional requirements (FR-01–FR-13)

| ID | Requirement | Pr. | Acceptance criterion | Test / status (tag pa2) |
|---|---|---|---|---|
| FR-01 | Sign-in with roles: applicant and administrator | M | Each role sees only its own screens; a request to the API of another role returns 403 | AT-01 test_auth, test_access_control / **Done** |
| FR-02 | AI onboarding extracts a structured profile (degree, field, country, GPA, language score, intake, budget, skills, interests, career goals) and asks follow-up questions | M | In 20 test dialogues ≥ 85% of stated fields extracted correctly; each missing required field triggers a question | AT-02 / Planned (DIP-45, DIP-46; Weeks 2–3) |
| FR-03 | Profile review and editing | M | Every field editable; a change recomputes eligibility and roadmap | AT-03 test_profile_api / **Done** (API) |
| FR-04 | Programme catalogue with filters by degree level, country and academic direction | M | Pilot catalogue of 20 Master’s programmes (fallback 10) offered by institutions on the Bolashak recommended list in Bolashak 2026 priority specialities; filters by country and direction return correct subsets; every pilot programme has exactly one direction tag; the level filter exists, other levels are outside the pilot | AT-04 test_programme_catalogue / **Partial**: catalogue API with level, country and field filters done (PR #36); pilot data open (DIP-53, DIP-54, Weeks 2–3); direction tag not scheduled (FR-13 has no card) |
| FR-05 | Requirement store: type, operator, value, pathway, source URL, tier, status, verification and validity dates | M | 100% of requirements have a source and a status | AT-05 test_requirements_schema / **Done** |
| FR-06 | Administrator verification workflow with queues of Stale, Missing, Unverified and Conflict records | M | A record moves through its life cycle; each change is logged | AT-06 test_admin_queue, test_verification_service / **Done** |
| FR-07 | Automatic transition of Verified records to Stale when the validity date passes; a changed source is flagged | M | With a simulated later date the record is Stale; with a changed source hash it is flagged | AT-07 test_freshness_job, test_freshness_rules / **Done** (both conditions); the flag sets source_changed_at but keeps the status, see FR-08 |
| FR-08 | Eligibility matching and gap analysis with outcomes and an explanation | M | On the 50 profile–programme pairs of direction B (10 profiles × 5 programmes): every requirement has an outcome and an explanation; accuracy ≥ 95%; false-Met ≤ 2%; every Unverified, Stale, Missing, Conflict or flagged requirement is Unknown (0 exceptions) | AT-08 test_matching_*, test_eligibility_* / **Partial**: matching, explanations and the eligibility endpoint are done and tested; Unverified, Stale, Missing and Conflict records and records without a Tier 1 source give Unknown. **Open:** at tag pa2 the engine does not read the changed-source flag, so a flagged record that is still Verified can give Met (and it is not listed in the administrator queue). T16 (Week 5; YouTrack card still to be created) makes it Unknown and adds a property test; full run of direction B in DIP-90 (Week 8) |
| FR-09 | Personalised roadmap ordered by verified deadlines and dependencies, with a reason per task | M | Every gap yields a task; dependencies respected; no task dated after its deadline | AT-09 test_roadmap_generator / **Partial**: generator done, endpoints DIP-41 (Week 2) |
| FR-10 | AI advisor retrieving only Verified records, citing source and date, refusing without a verified source | M | In the 60-question test every answerable question is answered with a citation and every unanswerable one is refused | AT-10 / Planned (DIP-47, DIP-48, DIP-49, DIP-50; Weeks 3–5) |
| FR-11 | Application shortlist, checklist and deadline tracking | S | Status changes persist; the checklist reflects the required items of the programme | AT-11 / Not in the Weeks 2–10 plan (Should; DIP-42, DIP-65 outside the plan) |
| FR-12 | E-mail reminders for deadlines and tasks | S | A reminder is sent at the configured interval before a deadline | AT-12 / Not in the Weeks 2–10 plan (Should; DIP-43 outside the plan) |
| FR-13 | Academic-direction recommendation: from the confirmed profile (education, GPA, skills, interests, career goals), ranked directions with a rationale and the catalogue programmes of the selected direction | S | For 10 synthetic profiles (5 if T9 is reduced) with a reference direction fixed by two independent labellers before the scorer is run (Section 7.2), the reference direction is in the top three for every profile; every recommendation shows its rationale (matched profile fields, including GPA where a direction has a GPA criterion); the list contains only catalogue programmes with the selected tag; each listed programme shows its own data status, source URL and verification date | AT-13 / Later stage (after the MVP); not scheduled for PA2; design done (Fig. 11) |

**FR-13 – Academic Direction Recommendations.** FR-13 is retained in the overall product roadmap but is not included in the current implementation and evaluation scope. Its implementation is planned for a later development stage, after the core MVP functionality has been completed and validated. Therefore, AT-13 is not scheduled for the current PA2 stage.

## 2. Non-functional requirements (NFR-01–NFR-09)

| ID | Requirement | Pr. | Acceptance criterion / test | National | Status |
|---|---|---|---|---|---|
| NFR-01 | Security: hashed passwords, JWT, role-based access, no secrets in the repository | M | Route audit test passes; repository scan finds no keys | NAT-03, NAT-06 | **Done** |
| NFR-02 | Privacy: only profile fields needed for matching; consent; account and data can be deleted; storage location | M | Deleting an account removes the profile and the chat history; consent logged; before the first real profile is stored, the database host is checked to be in Kazakhstan (data-centre location in the hosting contract, recorded in docs/); until then only synthetic profiles | NAT-01, 02, 04 | Planned (DIP-52, Week 3); hosting check open |
| NFR-03 | Grounding: the advisor never states a deadline or rule absent from Verified records | M | In the AI test set (direction D), zero unsupported deadlines and zero unsupported rules (requirement values or conditions); every factual claim is checked by two annotators against the cited Verified records | NAT-05 | Planned |
| NFR-04 | Explainability: every result shows rule, applicant value, source and verification date | M | No result in the test set lacks the four items | NAT-05 | **Done** (endpoint test) |
| NFR-05 | Data freshness: no record shown as Verified after its validity date | M | Time-travel test shows Stale | — | **Done** |
| NFR-06 | Performance: pages within 2 s, advisor within 10 s on the pilot | S | Measured on the demonstration environment (Section 7.3) | — | Not in the Weeks 2–10 plan (Should; DIP-73 outside the plan) |
| NFR-07 | Usability: core tasks completed unaided | S | SUS ≥ 70 with ≥ 8 participants (direction E) | — | Planned (DIP-75, Week 7; direction E) |
| NFR-08 | Maintainability: automated tests for rules and a CI pipeline | S | Pull requests run the tests; rules have unit tests | — | Partial: 990 tests, 98% coverage; CI is DIP-69 (Week 3) |
| NFR-09 | Reliability: invalid input and unavailable external services handled without data loss | S | Fault-injection tests for database and LLM failures return controlled errors | — | Partly planned: error handling DIP-51 (Week 2); fault-injection tests DIP-74 outside the plan (Should) |

## 3. National (domestic) requirements (NAT-01–NAT-08)

Domestic requirements were identified from the legislation of the Republic of Kazakhstan and checked for applicability to Pathly; each is mapped to an NFR or FR. The list is proposed for confirmation by the supervisor at the PA2 design review (Section 11).

| ID | Source | Requirement for Pathly | Applies | Mapped to |
|---|---|---|---|---|
| NAT-01 | Law No. 94-V “On Personal Data and Their Protection”, Art. 7–8 [3] | Consent before collection; collect only data needed for the stated purpose | Yes | NFR-02; consent screen (no YouTrack card yet) |
| NAT-02 | Law No. 94-V, Art. 12(2) [3] | Databases with personal data of citizens are stored in Kazakhstan | Yes | NFR-02; synthetic data until hosting in Kazakhstan (R07) |
| NAT-03 | Law No. 94-V, Art. 22 [3] | Legal, organisational and technical protection of personal data | Yes | NFR-01 |
| NAT-04 | Law No. 94-V, Art. 18 and 24 [3] | Rights of the data subject (including withdrawal of consent) and destruction of personal data | Yes | NFR-02; account deletion (DIP-52) |
| NAT-05 | Law No. 230-VIII “On Artificial Intelligence” (17 Nov 2025, in force 18 Jan 2026), Art. 7 and 21 [8] | Transparency and explainability: users are informed about automated processing and its consequences (Art. 7) and that a service or result is produced with AI (Art. 21) | Yes | Before onboarding the user is told that an AI system extracts the profile and may choose manual entry (FR-02); every advisor answer carries the label “AI answer based on verified records” with its sources (FR-10, NFR-03); the FR-13 ranking is labelled as a suggestion; eligibility is decided by rules, not by AI, and explained (NFR-04); checked in the S1 and S3 end-to-end tests |
| NAT-06 | ST RK ISO/IEC 27001-2015 (national adoption of ISO/IEC 27001) [9] | Information-security management practice | Voluntary; used as a checklist | NFR-01 security checklist |
| NAT-07 | Law No. 151-I “On Languages in the Republic of Kazakhstan” [10] | Kazakh as the state language and Russian alongside it in the interface | Partly: to confirm with the supervisor | Interface and advisor language of FR-02, FR-10: Russian and English in the MVP, Kazakh prepared (known limitation, diploma text Table 21) |
| NAT-08 | Bolashak selection rules, Government Decree No. 573 (11 Jun 2008, as amended) [11]; admission rules, MES Order No. 600 (31 Oct 2018, as amended) [12] | Requirement types and deadlines are taken from these official acts as Tier 1 sources | Yes (data, not software) | FR-05, FR-07; requirement kinds in the matching engine |

Checked and not applicable: the Unified ICT and information-security requirements (Government Decree No. 832 of 20 Dec 2016) apply to state bodies and to non-state systems integrated with state systems [13]; Pathly is not integrated with state systems.

References [3], [8]–[13] are the legal acts listed in [references below](#references).

## 4. Standards check (ISO/IEC/IEEE 29148, 42010)

**ISO/IEC/IEEE 29148:2018** defines requirements engineering processes and the content of requirements information items [1]. Its characteristics of individual requirements were applied as a checklist to Section 1:

| Characteristic | Finding in Pathly | Action |
|---|---|---|
| Unambiguous | Outcome names differed (“Meets / Action needed”, “Action” badge in mockup W2) | One vocabulary (Section 1); W2 updated in T16 (mockup corrected on 16 Dec 2026: [../prototype/w2-eligibility.html](../prototype/w2-eligibility.html)) |
| Verifiable | FR-05 checked only source and status; FR-07 had one test for two conditions | Criteria rewritten; FR-07 tested for expiry and for the changed hash |
| Singular | FR-07 mixed expiry and source change as one transition | Expiry → Stale; source change → flag (source_changed_at) until an administrator reviews the record. Because the flag alone does not stop Met, FR-08 now requires flagged records to give Unknown (T16, Week 6) |
| Consistent | pgvector in the proposal vs plain PostgreSQL in ADR-0001; FR-13 priority and method differed between documents | ADR-0001 is the reference; FR-13 is Should with rule-based scoring in all documents |
| Complete | Consent, data location, AI transparency and reliability missing | NAT-01–NAT-08 added; NFR-02 extended; NFR-09 added |
| Traceable | Implemented items linked to tests; planned items lacked IDs | AT-01–AT-13 assigned; traceability to PRs in Section 10.2 |

**ISO/IEC/IEEE 42010:2022** sets requirements for an architecture description [2]. Its concepts are used without claiming full conformance: stakeholders and concerns (Section 1), viewpoints and views as diagrams (Section 3), correspondences in the alignment table (Section 3), rationale in ADRs (Section 4).

**National requirements** are listed with their applicability in Section 1.3 (NAT-01–NAT-08) and mapped to NFR-01–NFR-04, FR-02, FR-05, FR-07 and FR-10. Their confirmation by the supervisor is pending and will be recorded in docs/supervisor_feedback.md.

## 5. Traceability and backlog

Requirement → acceptance test → automated test → pull request: [traceability.md](traceability.md). Prioritised backlog and task plan: [backlog.md](backlog.md).

## References

- [1] ISO/IEC/IEEE 29148:2018, Systems and software engineering — Life cycle processes — Requirements engineering, 2nd ed., ISO, 2018. [Online]. Available: https://www.iso.org/standard/72089.html
- [2] ISO/IEC/IEEE 42010:2022, Software, systems and enterprise — Architecture description, 2nd ed., ISO, 2022. [Online]. Available: https://www.iso.org/standard/74393.html
- [3] Law of the Republic of Kazakhstan “On Personal Data and Their Protection,” No. 94-V, May 21, 2013 (as amended). [Online]. Available: https://adilet.zan.kz/rus/docs/Z1300000094 (accessed Dec. 16, 2026).
- [4] M. J. Mokarrama, S. Khatun, and M. S. Arefin, “A content-based recommender system for choosing universities,” Turk. J. Elec. Eng. Comp. Sci., vol. 28, no. 4, pp. 2128–2142, 2020, doi: 10.3906/elk-1911-37.
- [5] Z. Ji et al., “Survey of hallucination in natural language generation,” ACM Comput. Surv., vol. 55, no. 12, Art. no. 248, 2023, doi: 10.1145/3571730.
- [6] Z. Chen, D. Zou, H. Xie, H. Lou, and Z. Pang, “Facilitating university admission using a chatbot based on large language models with retrieval-augmented generation,” Educ. Technol. Soc., vol. 27, no. 4, pp. 454–470, 2024, doi: 10.30191/ETS.202410_27(4).TP02.
- [7] Anthropic, “Pricing,” Claude Docs. [Online]. Available: https://docs.claude.com/en/docs/about-claude/pricing (accessed Dec. 15, 2026).
- [8] Law of the Republic of Kazakhstan “On Artificial Intelligence,” No. 230-VIII, Nov. 17, 2025 (in force Jan. 18, 2026; as amended by Law No. 326-VIII of Jun. 24, 2026). [Online]. Available: https://adilet.zan.kz/rus/docs/Z2500000230 (accessed Dec. 16, 2026).
- [9] ST RK ISO/IEC 27001-2015, Information technology — Security techniques — Information security management systems — Requirements, national standard of the Republic of Kazakhstan, mentioned by the Ministry of Trade and Integration: https://www.gov.kz/memleket/entities/mti/press/media/details/27868; international edition ISO/IEC 27001:2022: https://www.iso.org/standard/27001 (accessed Dec. 15, 2026).
- [10] Law of the Republic of Kazakhstan “On Languages in the Republic of Kazakhstan,” No. 151-I, Jul. 11, 1997 (as amended). [Online]. Available: https://adilet.zan.kz/rus/docs/Z970000151_ (accessed Dec. 15, 2026).
- [11] Decree of the Government of the Republic of Kazakhstan No. 573 “On approval of the Rules for the selection of applicants for the award of the Bolashak international scholarship,” Jun. 11, 2008 (as amended by Decree No. 416 of May 20, 2026). [Online]. Available: https://adilet.zan.kz/rus/docs/P080000573_ (accessed Dec. 16, 2026).
- [12] Order of the Minister of Education and Science of the Republic of Kazakhstan No. 600 “On approval of the Typical rules of admission to education organisations implementing programmes of higher and postgraduate education,” Oct. 31, 2018, registered by the Ministry of Justice under No. 17650 (as amended). [Online]. Available: https://adilet.zan.kz/rus/docs/V1800017650 (accessed Dec. 16, 2026).
- [13] Decree of the Government of the Republic of Kazakhstan No. 832 “On approval of the uniform requirements in the field of information and communication technologies and information security,” Dec. 20, 2016 (as amended). [Online]. Available: https://adilet.zan.kz/rus/docs/P1600000832 (accessed Dec. 16, 2026).
