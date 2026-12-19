# Evaluation protocol

The evaluation design (directions A–E and AT-13, metrics and targets, baselines B1–B5, data sets, ground truth, annotators, measurement conditions and protocols) is fixed in [docs/evaluation.md](../docs/evaluation.md), Sections 9.1–9.4b, before any run. Targets are not changed after a measurement without a stated reason. This replaces the earlier draft (M1–M7), whose open thresholds for grounded answers and refusals are now set in direction D (correctness ≥ 90%, refusal accuracy ≥ 90%).

## Runs and where their results go

| Direction | What is measured | Card, owner and week (plan of 16 Dec 2026) | Result file (created by the run) |
|---|---|---|---|
| B | Eligibility accuracy, false-Met, Unknown for non-Verified, expired and flagged records | labels DIP-89 (D. Medeubek, Week 5); run DIP-90 (A. Jaxygaliyev, Week 8) | `results/B-<date>.csv` |
| A | Programme data correct, sourced and current | DIP-55 (A. Jaxygaliyev, Week 4) | `results/A-<date>.csv` |
| AT-13 | FR-13 reference direction in the top three | Not scheduled for PA2 (FR-13 at a later stage, after the MVP) | `results/AT13-<date>.csv`; labels in `at13_labels.csv` (committed before the run) |
| C | Roadmap next-action correctness, violations, expert rating | DIP-91 (D. Medeubek, Week 8) | `results/C-<date>.csv` |
| D | Advisor correctness, citation precision, refusals, unsupported claims vs B4, B5 | DIP-92 (A. Jaxygaliyev, Week 8) | `results/D-<date>.csv` |
| E | Time, completeness, errors with and without Pathly; SUS | sessions DIP-75 (A. Jaxygaliyev, Week 7); comparison DIP-93 (D. Medeubek, Week 8); analysis DIP-94 (Week 9) | `results/E-<date>.csv` |

No run has taken place at tag `pa2`, so `results/` does not exist yet. Every result file records the commit hash, the date and, for LLM runs, the model name and version.

## Data rules
Use only public information and synthetic applicant data. No real applicant data or documents in the repository. Study participants are identified by number only.
