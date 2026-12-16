# Diagrams

Editable sources of the architecture diagrams. Exports (PNG and SVG) are in [docs/img/](../docs/img/); the list with figure numbers and what each diagram shows is in [docs/architecture.md](../docs/architecture.md), Section 4.

| Fig. (PA2 report) | Source | Format |
|---|---|---|
| 1 System context | `system-context.mmd` | Mermaid |
| 2 Use cases | `use-cases.py` | Python (matplotlib) |
| 3 Components | `components.dot` | Graphviz |
| 4 Deployment | `deployment.py` | Python (matplotlib) |
| 5 Entity-relationship | `erd-key.dot` (key attributes); `erd.mmd` (all attributes) | Graphviz; Mermaid |
| 6 State of a requirement record | `record-status.py` (figure); `record-status.mmd` (transition list) | Python; Mermaid |
| 7 Activity | `activity.py` | Python (matplotlib) |
| 8 Sequence | `sequence.mmd` | Mermaid |
| 14 Ten-week plan | `gantt.py` | Python (matplotlib) |

`record-status.mmd` and `record-status.py` must show the same transitions as the code. How this is checked:

- **Automated:** [check_state_diagram.py](check_state_diagram.py) parses `record-status.mmd` and compares its transitions with `ALLOWED_TRANSITIONS` in `src/backend/app/domain/verification.py` and with the expected set in `tests/backend/test_verification_rules.py` (`python3 diagrams/check_state_diagram.py`).
- **Backend test:** `tests/backend/test_verification_rules.py` does **not** read the Mermaid file; it holds a set of 15 transitions written out by hand from it and compares that set with `ALLOWED_TRANSITIONS`.
- **Manual:** `record-status.py` (Figure 6) places each arrow by hand and has no machine-readable list of transitions; it was compared with the Mermaid file by reading it on 16 Dec 2026 (15 transitions, identical).

The entity-relationship diagrams show the data model: the 15 tables created by the migrations in `src/backend/db/migrations/` and the planned tables (conversations, messages, reminders, academic_directions, direction_recommendations), drawn dashed.

`archive-pa1/` keeps the PA1 drafts of the activity, component and use-case diagrams that the PA2 sources replaced (exports in `docs/img/archive-pa1/`). They are not maintained.

## Regenerate the exports
From the repository root:
```
pip install matplotlib                      # Python sources
sudo apt install graphviz                   # or: brew install graphviz
npm install -g @mermaid-js/mermaid-cli      # Mermaid sources
sh diagrams/export.sh
```
