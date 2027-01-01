# ADR-0002: Eligibility engine

Status: **Accepted and implemented. To confirm with the supervisor (Altynbek Seitenov).**

## Context
Pathly compares an applicant's profile (degree, GPA, language tests, exams, work experience, documents) with the requirements of a chosen programme. Applicants decide where to apply based on the result, so they must be able to see how it was reached (FR-08, NFR-04).

## Problem
The most harmful error is a false "Met": the applicant relies on it and applies without meeting the real requirement. It can come from a wrong comparison, but also from a correct comparison with a requirement that was never confirmed or has expired. The system must not report "Met" in either case.

## Alternatives considered
| Option | For | Against |
|---|---|---|
| AI/LLM-based evaluation | Reads free-text requirements; little code per rule | The same input can give different answers; it can invent a value; the reason cannot be checked step by step |
| Manual evaluation by a person | Handles unusual cases and exceptions | Slow, does not scale to every applicant and programme, and depends on who evaluates |
| **Deterministic rule-based engine** | The same input always gives the same result; every result can be explained and tested | Every kind of requirement needs a rule and structured data |

## Decision
Eligibility is decided by a deterministic rule-based matching engine. AI takes no part in the decision.

The engine checks one requirement against one profile, always in this order:
1. **Record status.** If the requirement is not Verified on the day of the check, the result is Unknown and nothing is compared.
2. **Profile value.** If the profile lacks the value, the result is Unknown and says what to enter.
3. **Normalisation.** A GPA is converted to the 4.0 scale; IELTS and TOEFL are compared through a concordance table. The explanation names the conversion.
4. **Comparison** with the required value: at least, at most, equals, one of, exists, before a date.
5. **Explanation** in plain language with the values used.

### Outcomes
| Outcome | Meaning |
|---|---|
| Met | The requirement is Verified and the profile satisfies it |
| Not met | The requirement is Verified and the profile does not satisfy it |
| Pending | The requirement is Verified and the applicant plans the test or exam but has no result yet |
| Unknown | There is not enough reliable information to decide |

### Unconfirmed and expired requirements
A requirement counts as Verified only if it was verified against a Tier 1 source (an official page or document) and its validity date has not passed. An Unverified, Missing, Conflict or Stale (expired) requirement always gives **Unknown, never Met**, even when the applicant's value looks sufficient. The status is checked before the profile is read, so no later step can turn such a requirement into Met.

## Consequences
**Advantages**
- Predictable: the same profile, requirement and date give the same result.
- Transparent: each result carries an explanation and the status of the record.
- Reproducible: the engine uses no database, network or clock (the date is an input), so it is tested directly.

**Disadvantages**
- Rules are maintained by hand: a new kind of requirement needs code and tests.
- The engine cannot interpret complex or free-text requirements. An administrator must enter them as structured values, and what cannot be compared is Unknown.
- Applicants see Unknown more often when records are not re-verified in time.

## Related
- Code: [`src/backend/app/domain/matching/`](../../src/backend/app/domain/matching/); record status in [`records.py`](../../src/backend/app/domain/records.py)
- Tests: [`test_matching_engine.py`](../../tests/backend/test_matching_engine.py), [`test_matching_catalogue.py`](../../tests/backend/test_matching_catalogue.py)
- [ADR-0001: technology stack](ADR-0001-tech-stack.md), [architecture description](../architecture.md)
