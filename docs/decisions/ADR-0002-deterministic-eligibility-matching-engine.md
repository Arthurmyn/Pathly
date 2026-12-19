# ADR-0002: Deterministic eligibility matching engine

Status: **Accepted by the team and implemented** (PR #38, #40, tests PR #39; tag `pa2`). Open: flagged records (changed source) are not yet Unknown — task T16, see [../prototype/proof-of-concept.md](../prototype/proof-of-concept.md). **Supervisor confirmation: pending** (PA2 design review).

## Context
Eligibility results drive applicant decisions; a false Met is the most harmful error (FR-08, NFR-04, NFR-05; low specificity of content-based recommenders (Mokarrama et al., 2020)). Results must be explainable and testable.

## Decision
A pure-Python module (no database, no clock, no framework) evaluates one requirement against one profile in fixed order: status check → profile value check → normalisation (GPA scales, IELTS/TOEFL concordance) → operator → explanation. Outcomes: Met, Not met, Pending, Unknown. Any record that is not Verified on the evaluation day gives Unknown before the profile is read.

## Alternatives considered
(a) ML classifier on admission outcomes; (b) LLM judges eligibility from retrieved text; (c) rules inside SQL queries.

## Rationale
A false Met is the most harmful error, so the decision must be reproducible and testable without a database or a model: the same profile and record always give the same outcome, and property tests can check that no non-Verified record gives Met. The evaluation order puts the status check first, so unusable data never reaches the profile comparison.

## Trade-offs (advantages and disadvantages)
Chosen: explainable, reproducible, unit- and property-testable; requirements must be structured by administrators. (a) No open outcome data for Kazakhstan, opaque. (b) Hallucination risk (Ji et al., 2023), not reproducible. (c) Hard to test without a database, explanations awkward to build.

## Consequences
All four outcomes carry rule, applicant value, source and date (NFR-04). Adding a requirement kind needs code and tests. The LLM is never on the path that decides eligibility.

Related: [ADR-0001](ADR-0001-tech-stack.md), [../architecture.md](../architecture.md), proof of concept [../prototype/proof-of-concept.md](../prototype/proof-of-concept.md).
