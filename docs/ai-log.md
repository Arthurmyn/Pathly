# AI use log

This log records the use of artificial intelligence tools by Dinara Medeubek in the Pathly diploma project, as required by the methodical guidelines of the department (diploma text, Appendix D). Columns follow Table D1 of the diploma text.

## Scope of use

AI (Claude, Anthropic, used through claude.ai) was used to **generate documents from existing project sources**: the Git repository of the project (code, migrations, tests, commit and pull-request history at tag `pa2`) and the diploma document. Three documents also used a source supplied by the author outside these two: the official texts of the legal acts cited in the national requirements (row 3), the survey export (row 6) and screenshots of the YouTrack board (row 7); each is named in its row.

AI did not produce interview, survey or evaluation data, and it did not take requirements, architecture or implementation decisions. Every generated document was checked by the author against its source before use, and the author is responsible for the whole content.

## Log

| # | Date | Tool | Source | Document generated | Verification by the author |
|---|---|---|---|---|---|
| 1 | Oct–Dec 2026 | Claude (Anthropic), claude.ai | Diploma document; repository documents (`docs/`) | PA1 report text and tables; requirements-engineering process diagram in UML activity notation | Facts checked against `docs/` and the diploma text; process steps checked against the RE process |
| 2 | 15–16 Dec 2026 | Claude (Anthropic), claude.ai | Diploma document; repository at tag `pa2` (code, tests, `git log`); public MVP built from the repository | PA2 report text, tables, plan and risk register; screenshots of the MVP; formatted test and coverage output | Requirement IDs, PR numbers and commit hashes checked with `git log`; test suite re-run (288 and 990 tests passed, 98% coverage) |
| 3 | 15–16 Dec 2026 | Claude (Anthropic), claude.ai | Diploma document; official texts of the cited legal acts | National requirements table NAT-01–NAT-08 | Each act and article checked in an official legal database; list to be confirmed by the supervisor |
| 4 | 15–16 Dec 2026 | Claude (Anthropic), claude.ai | Migrations, code and tests in the repository; diploma document | Diagram sources and exports in `diagrams/` and `docs/img/` (Figures 1–8, 14); mockups W5 (`docs/prototype/fr13-directions.html`) and corrected W2 (`docs/prototype/w2-eligibility.html`) | Diagrams compared with the migrations, `ALLOWED_TRANSITIONS` and the diploma text; mockups compared with the diploma mockups and the SRS vocabulary |
| 5 | 16 Dec 2026 | Claude (Anthropic), claude.ai | PA2 report (row 2); repository at tag `pa2` and its Git history | Repository documentation: `docs/requirements/`, `docs/project-management/`, `docs/prototype/` (proof of concept, API examples), evidence index in `docs/evidence.md`, `docs/CONTRIBUTION_LOG.md`, E5 interview record; scripts that generate or check these documents (`generate_api_examples.py`, `check_docs.py`, `check_traceability.py`, `check_plan.py`, `check_state_diagram.py`, `diagrams/export.sh`) | Check scripts pass; API examples are real responses of the code; contribution data read from `git log` |
| 6 | 16 Dec 2026 | Claude (Anthropic), claude.ai | Google Forms survey export, supplied by the author | Survey record `docs/survey_e7_e11.md` and the anonymised export in `docs/data/` | Counts recomputed by script; anonymised file compared row by row with the original. The original export (submission timestamps and one first name in a free-text answer) was processed by the AI tool in this step |
| 7 | 16 Dec 2026 | Claude (Anthropic), claude.ai | Screenshots of the YouTrack board (cards DIP-20, DIP-21, DIP-41–DIP-98), supplied by the author; PA2 report estimates; repository | Plan of Weeks 2–10: `docs/project-management/` (sprint plan, effort estimate, risk register, `check_plan.py`), `docs/requirements/backlog.md`, Gantt chart `diagrams/gantt.py`; status updates in the SRS, traceability and evaluation documents | Card IDs, titles and assignees compared with the board; arithmetic checked by `check_plan.py`; estimates of cards without a PA2 estimate are size-class proposals to be confirmed by each owner |

## How to add a row

Add a row in the same pull request as the document it describes: the source the document was generated from, the document, and how it was checked.
