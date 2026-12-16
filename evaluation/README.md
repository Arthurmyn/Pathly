# Evaluation protocol

The evaluation design (directions A–E and AT-13, metrics and targets, baselines B1–B5, data sets, ground truth, annotators, measurement conditions and protocols) is fixed in [docs/evaluation.md](../docs/evaluation.md), Sections 9.1–9.4b, before any run. Targets are not changed after a measurement without a stated reason. This replaces the earlier draft (M1–M7), whose open thresholds for grounded answers and refusals are now set in direction D (correctness ≥ 90%, refusal accuracy ≥ 90%).

## Runs and where their results go

| Direction | What is measured | Task and week | Result file (created by the run) |
|---|---|---|---|
| B | Eligibility accuracy, false-Met, Unknown for non-Verified, expired and flagged records | T8, Week 6 | `results/B-<date>.csv` |
| A | Programme data correct, sourced and current | T19, Week 7 | `results/A-<date>.csv` |
| AT-13 | FR-13 reference direction in the top three | T9, Week 8 | `results/AT13-<date>.csv`; labels in `at13_labels.csv` (committed before the run) |
| C | Roadmap next-action correctness, violations, expert rating | owner A. Jaxygaliyev, Week 9 | `results/C-<date>.csv` |
| D | Advisor correctness, citation precision, refusals, unsupported claims vs B4, B5 | T6, Week 9 | `results/D-<date>.csv` |
| E | Time, completeness, errors with and without Pathly; SUS | T14, Week 10 | `results/E-<date>.csv` |

No run has taken place at tag `pa2`, so `results/` does not exist yet. Every result file records the commit hash, the date and, for LLM runs, the model name and version.

## Data rules
Use only public information and synthetic applicant data. No real applicant data or documents in the repository. Study participants are identified by number only.
