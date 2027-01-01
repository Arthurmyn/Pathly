# Evaluation protocol

## Tests
1. **AI grounding:** 50 questions answerable from the verified knowledge base + 10 unanswerable questions. The assistant must cite sources for the first set and refuse for the second.
2. **Requirement accuracy:** 30 program-requirement samples compared with official sources.
3. **Usability:** five tasks and the SUS questionnaire with at least 8 participants. Session guide and records: [usability](usability/README.md) (DIP-75; no session held yet).
4. **Performance:** page load and AI response timing.

## Targets
| ID | Metric | Target |
|---|---|---|
| M1 | Requirement accuracy | >= 95% |
| M2 | Fabricated deadlines | 0 |
| M3 | Grounded answers with correct source (answerable set) | TODO (define threshold) |
| M4 | Correct refusals (unanswerable set) | TODO (define threshold) |
| M5 | SUS score | >= 70 |
| M6 | Page load time | < 2 s |
| M7 | AI response time | < 10 s |

M3 and M4 thresholds are not specified in the brief; confirm with the source document.

M6 was measured on 1 January 2027; M7 still needs a run with a real model. See [docs/evaluation.md, section 9.7](../docs/evaluation.md#97-performance-nfr-06).

## Data rules
Use only public information and synthetic applicant data. No real applicant data or documents in the repository.

## Datasets
- [`datasets/edge-cases.json`](datasets/edge-cases.json): synthetic edge cases (stale, conflicting, missing and unverified records, values and dates on thresholds), with synthetic applicant profiles and expected outcomes. Listed in [docs/evaluation.md, section 9.6](../docs/evaluation.md#96-dataset-edge-cases) (DIP-57). Load them only into an evaluation database: `python -m app.jobs.seed_edge_cases`.
