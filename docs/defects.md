# Defect register and known limitations (DIP-76)

Status on 1 January 2027, version `ba59736`. Scenarios S1 to S3 are those of [tests/e2e](../tests/e2e/README.md): S1 a new applicant creates a profile in the chat, S2 eligibility and roadmap, S3 the advisor.

## Where the findings come from

| Source | State | Findings |
|---|---|---|
| Usability sessions with SUS (DIP-75) | Prepared, **no session held yet** ([guide](../evaluation/usability/README.md) on branch `DIP-75-usability-sessions`) | None recorded. Nothing is invented here: after the sessions, add each observation to the table below. |
| Testing (DIP-70 to DIP-74) | Done | Fixed in those tasks: a failed commit answered 200 (DIP-74), `inf` and NUL values gave a 500 (DIP-74), secrets and ports (DIP-72), pages over budget and slow queries (DIP-73). |
| Security review (DIP-72) | Done | Open points O-1 to O-6 in [security-checklist.md](security-checklist.md). |
| Accessibility (DIP-66) | Automated part done | The manual checks in [accessibility-checklist.md](accessibility-checklist.md) have not been ticked. |
| Performance (DIP-73) | Done | Advisor time with a real model not measured ([evaluation.md](evaluation.md#97-performance-nfr-06)). |

## Triage rules
- **Blocker:** a person cannot finish S1, S2 or S3, or sees a wrong eligibility result, or loses data. Fixed before the task is closed.
- **Major:** the scenario can be finished but with a detour or a confusing message. Fixed if it is small; otherwise a known limitation.
- **Minor:** cosmetic or rare. Known limitation.

## Register

| ID | Finding | Class | Blocks S1 to S3? | Decision |
|---|---|---|---|---|
| D-1 | Failed database commit answered 200 and lost data | Blocker | Yes (S1, S2) | Fixed in DIP-74 |
| D-2 | A model answer with `1e999` or a NUL byte gave a 500 | Major | S1 | Fixed in DIP-74 |
| D-3 | A failed extraction leaves an empty open draft | Minor | No: the next message uses it and nothing from the failed call is saved | Known limitation |
| D-4 | Advisor 10-second target not timed with a real model | Major | No: S3 passes; only the time is unknown | Known limitation until a model key is used for a timed run (DIP-73 deviation) |
| D-5 | Manual accessibility checks (screen reader, zoom, keyboard, phone) are not done | Major | Unknown | Known limitation; run the checklist before release |
| D-6 | No Content-Security-Policy; token in `sessionStorage` (O-1, O-2) | Medium security | No | Known limitation, see the security checklist |
| D-7 | Rate limits per worker, no account lock-out; public `/docs` (O-3, O-4) | Low | No | Known limitation |
| D-8 | Source checker DNS race; container changes not run in Docker (O-5, O-6) | Low | No | Known limitation |
| D-9 | Findings of the usability sessions | - | - | Add rows here after DIP-75 sessions; re-triage with the rules above |

## Evidence that S1 to S3 are not blocked
`npm run e2e` (real API, real PostgreSQL 16, Chrome, scripted language model) on `ba59736`: S1, S2, S3 **3 passed**. The backend suite covers the failure cases (DIP-74). This does not replace the sessions: the scripted model does not measure how well a real model reads applicants or answers, and real users have not been observed.

## Closing condition
"No open defect blocks S1 to S3" is true for the defects listed above. It must be checked again when D-9 is filled in.
