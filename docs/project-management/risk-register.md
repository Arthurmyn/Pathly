# Risk register

> Consistent with the PA2 report *PA2_Medeubek_Dinara_Pathly_v12.docx* (Section 9). Implementation status is the state of the repository at tag `pa2` (commit `3668e82`), not the diploma text. "Section N" in the text below refers to the PA2 report; repository files are linked.

Exposure (p × cost) of every row is re-computed by [check_plan.py](check_plan.py).

**Qualitative:** p = probability (0.1–0.9), I = impact (1 negligible – 5 critical), score = p × I; level High ≥ 2.0, Medium 1.0–1.9, Low < 1.0. **Quantitative:** cost = rework hours (or money) if the risk occurs; exposure = p × cost. **Trigger:** the observable sign that the risk is happening, checked at every weekly update. **Financial:** LLM use is about 10 M input and 1.5 M output tokens for development and evaluation; at USD 1 and USD 5 per million tokens for a small hosted model [7] this is about USD 18, budgeted at USD 50 (R05).

| ID | Risk | p / I / score | Cost | p × cost | Owner | Trigger | Response |
|---|---|---|---|---|---|---|---|
| R01 | Met shown for wrong, unverified or changed data | 0.3 / 5 / 1.5 M | 12 h | 3.6 h | DM | Any false-Met in B or a property-test failure | Tier 1 only; property tests; T16 |
| R02 | Advisor states an unsupported deadline or rule | 0.4 / 5 / 2.0 H | 10 h | 4.0 h | DM | Unsupported claim in the AT-10 dry run | ADR-0003 validator; refusal |
| R03 | Pilot data entry slower than planned | 0.4 / 3 / 1.2 M | 6 h | 2.4 h | DM, AJ | < 5 programmes Verified by mid-Week 5 | Split 10 + 10; fallback 10 Master’s |
| R04 | Remaining work exceeds 87 h of task time | 0.5 / 4 / 2.0 H | 5 h | 2.5 h | DM | Logged hours > E + 20% at sprint end | Descoping rule |
| R05 | LLM cost over budget (financial) | 0.2 / 2 / 0.4 L | USD 50 | USD 10 | DM | Spend > USD 25 before Week 9 | Small model, caching, spending limit |
| R06 | FR-13 ranking misses the expected direction | 0.4 / 3 / 1.2 M | 5 h | 2.0 h | DM | < 8/10 in the top three in the first run | Revise the direction criteria from the labelling guide, not from the test profiles (data, not code); record the change and re-run on 5 new profiles labelled the same way |
| R07 | Real personal data stored outside Kazakhstan (NAT-02) | 0.3 / 4 / 1.2 M | 8 h | 2.4 h | DM, AJ | A real user profile is requested | Synthetic data only in the diploma scope, so no hosting fee is planned; moving to hosting in Kazakhstan (8 h) only before real profiles; consent |
| R08 | Profile data sent to an external LLM | 0.4 / 4 / 1.6 M | 6 h | 2.4 h | DM | The PII test or a weekly prompt-log scan finds a name, e-mail, phone number, IIN or user ID | Allow-list prompt builder (degree, field, GPA, test scores, intake, skills, interests, goals only); a test with injected names, e-mails, phone numbers and IINs fails if any reaches a prompt; prompts logged without user IDs; provider API terms on training and retention checked before use; consent text names the provider (NAT-01); manual profile entry without the LLM |
| R09 | Fewer than 8 study participants | 0.3 / 3 / 0.9 L | 3 h | 0.9 h | DM | < 8 sign-ups by end of Week 8 | Recruit AITU students from Week 7 |
| R10 | Team member tasks (DIP-41, 44–46) late | 0.4 / 3 / 1.2 M | 4 h | 1.6 h | AJ | Card not in review by its “needed by” week | Stubs of the interfaces; dependency table |
| R11 | Individual contribution not traceable | 0.1 / 3 / 0.3 L | 2 h | 0.2 h | DM | A merged change without an approved PR or task key | Section 10; PR template |

Total exposure is about 22 h and USD 10. R03 and R04 (4.9 h) are already covered by the pessimistic estimate of T7 and by the descoping rule. The remaining 17 h are expected values across risks that will not all occur; the reserve is the 2.0 h buffer plus 8.8 h from descoping. If logged rework passes this reserve, direction E is reduced to the SUS questionnaire and completion time (saves about 3 h) after agreement with the supervisor.
