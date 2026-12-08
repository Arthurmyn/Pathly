# Diagrams

Editable [Mermaid](https://mermaid.js.org/) sources: `system-context.mmd`, `use-cases.mmd`, `components.mmd`, `erd.mmd`, `activity.mmd`, `sequence.mmd` and `record-status.mmd` (status transitions of a requirement or deadline, DIP-30). They are drafts that match the current project description; review them with the supervisor. Readable SVG and PNG exports are in `docs/img/`.

The entity-relationship diagram shows the planned data model. The migrations in `src/backend/db/migrations/` create the catalogue tables (`universities`, `sources`, `programmes`, `requirements`, `deadlines`) and the applicant tables (`users`, `applicant_profiles`, `applications`, `eligibility_results`, `roadmaps`, `roadmap_tasks`, `roadmap_task_dependencies`). DIP-26 adds `verification_log` and `knowledge_chunks`; DIP-32 adds `source_snapshots`. Reminders, conversations and messages are not created yet.

## Export to SVG or PNG
```
npm install -g @mermaid-js/mermaid-cli
mmdc -i diagrams/components.mmd -o docs/img/components.svg -b white
mmdc -i diagrams/components.mmd -o docs/img/components.png -b white -s 2
```
Alternatively paste the source into https://mermaid.live and export from there.
