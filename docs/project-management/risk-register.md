# Risk register

> Updated on 16 Dec 2026 for the plan of Weeks 2–10 ([sprint-plan.md](sprint-plan.md)): R03, R04, R06, R09 and R10 changed, R12 and R13 added. Week numbers follow the new numbering (all work up to tag `pa2` is Week 1).

> Consistent with the PA2 report *PA2_Medeubek_Dinara_Pathly_v12.docx* (Section 9). Implementation status is the state of the repository at tag `pa2` (commit `3668e82`), not the diploma text. "Section N" in the text below refers to the PA2 report; repository files are linked.

Exposure (p × cost) of every row is re-computed by [check_plan.py](check_plan.py).

**Qualitative:** p = probability (0.1–0.9), I = impact (1 negligible – 5 critical), score = p × I; level High ≥ 2.0, Medium 1.0–1.9, Low < 1.0. **Quantitative:** cost = rework hours (or money) if the risk occurs; exposure = p × cost. **Trigger:** the observable sign that the risk is happening, checked at every weekly update. **Financial:** LLM use is about 10 M input and 1.5 M output tokens for development and evaluation; at USD 1 and USD 5 per million tokens for a small hosted model [7] this is about USD 18, budgeted at USD 50 (R05).

| ID | Risk | p / I / score | Cost | p × cost | Owner | Trigger | Response |
|---|---|---|---|---|---|---|---|
| R01 | Met shown for wrong, unverified or changed data | 0.3 / 5 / 1.5 M | 12 h | 3.6 h | DM | Any false-Met in B or a property-test failure | Tier 1 only; property tests; T16 |
| R02 | Advisor states an unsupported deadline or rule | 0.4 / 5 / 2.0 H | 10 h | 4.0 h | DM | Unsupported claim in the AT-10 dry run | ADR-0003 validator; refusal |
| R03 | Pilot data entry slower than planned (DIP-54 is estimated for 10 programmes; on the board one member enters all requirements) | 0.4 / 3 / 1.2 M | 6 h | 2.4 h | DM, AJ | < 5 programmes Verified by mid-Week 3 | Fallback 10 Master’s programmes (FR-04); DIP-55 re-check limited to a sample |
| R04 | Remaining work exceeds the task capacity of 130.5 h per member (buffers 1.1 h and 2.1 h) | 0.5 / 4 / 2.0 H | 5 h | 2.5 h | DM, AJ | Logged hours > E + 20% at sprint end | Descoping rule: stretch cards not started, then pilot 10, then reduced direction E |
| R05 | LLM cost over budget (financial) | 0.2 / 2 / 0.4 L | USD 50 | USD 10 | DM | Spend > USD 25 before Week 9 | Small model, caching, spending limit |
| R06 | FR-13 ranking misses the expected direction (applies at the later stage in which FR-13 is implemented) | 0.4 / 3 / 1.2 M | 5 h | 2.0 h | DM | < 8/10 in the top three in the first run | Revise the direction criteria from the labelling guide, not from the test profiles (data, not code); record the change and re-run on 5 new profiles labelled the same way |
| R07 | Real personal data stored outside Kazakhstan (NAT-02) | 0.3 / 4 / 1.2 M | 8 h | 2.4 h | DM, AJ | A real user profile is requested | Synthetic data only in the diploma scope, so no hosting fee is planned; moving to hosting in Kazakhstan (8 h) only before real profiles; consent |
| R08 | Profile data sent to an external LLM | 0.4 / 4 / 1.6 M | 6 h | 2.4 h | DM | The PII test or a weekly prompt-log scan finds a name, e-mail, phone number, IIN or user ID | Allow-list prompt builder (degree, field, GPA, test scores, intake, skills, interests, goals only); a test with injected names, e-mails, phone numbers and IINs fails if any reaches a prompt; prompts logged without user IDs; provider API terms on training and retention checked before use; consent text names the provider (NAT-01); manual profile entry without the LLM |
| R09 | Fewer than 8 study participants | 0.3 / 3 / 0.9 L | 3 h | 0.9 h | AJ | < 8 sign-ups by end of Week 6 | Recruit AITU students from Week 5 (sessions DIP-75 in Week 7) |
| R10 | A card the other member depends on is late (e.g. DIP-44/45 for the advisor, DIP-58 for the frontend pages, DIP-75 for direction E) | 0.4 / 3 / 1.2 M | 4 h | 1.6 h | DM, AJ | Card not in review by the week in the sprint plan | Stubs of the interfaces; dependency table |
| R11 | Individual contribution not traceable | 0.1 / 3 / 0.3 L | 2 h | 0.2 h | DM | A merged change without an approved PR or task key | Section 10; PR template |
| R12 | Work without a YouTrack card is forgotten: T16 (flagged records → Unknown, Must) | 0.3 / 5 / 1.5 M | 4 h | 1.2 h | DM | No card for T16 by the start of Week 2 | Create the card; property test for flagged records in the DoD of M2 |
| R13 | Overload of A. Jaxygaliyev in Weeks 7–8 (16.6 h and 15.7 h) | 0.5 / 3 / 1.5 M | 3 h | 1.5 h | AJ | DIP-71 or DIP-75 not in review by the end of Week 7 | Start DIP-92 question set early; DIP-71 limited to S1–S3; stretch cards of Week 9 not started |

Total exposure is about 24.7 h and USD 10 (updated 16 Dec 2026 for the Weeks 2–10 plan; R12 and R13 added). R03 and R04 (4.9 h) are covered by the pessimistic estimate of DIP-54 and by the descoping rule. The remaining 19.8 h are expected values across risks that will not all occur; the reserve is the buffer of both members (3.2 h) plus the stretch cards that are not started when time runs short (26.4 h, [effort-estimate.md](effort-estimate.md), Section 5). If logged rework passes this reserve, the pilot is reduced to 10 programmes and direction E to the SUS questionnaire and completion time, after agreement with the supervisor.
