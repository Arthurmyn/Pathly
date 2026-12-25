# Pilot programmes and programme template (DIP-53)

The pilot catalogue holds 20 programmes at 20 institution records (Oxford is split into undergraduate and graduate, as its admissions are). The collection sheet is committed as [data/pilot-programmes.csv](data/pilot-programmes.csv). The website loads it through `src/frontend/scripts/import_pilot_programmes.py` into `src/frontend/lib/data/catalogue.json` (universities, programmes, requirement records) and `pilot-programmes.json` (the cells as collected). The Programmes and Institutions pages show only these records.

## The list

| Level | Count | Programmes |
|---|---|---|
| Bachelor | 6 | Georgia Tech BS CS, Purdue BS CS, Edinburgh BSc CS, Toronto BSc CS, Cambridge BA CS, Oxford BA CS (see note) |
| Master | 8 | Stanford MS CS, Harvard SM Data Science, Berkeley MEng EECS, Columbia MS CS, NYU Courant MS CS, CMU MSCS, Cornell MEng CS, Johns Hopkins MSE CS |
| PhD / DPhil | 6 | MIT EECS, Princeton CS, Yale CS, Duke CS, Imperial Computing, Oxford DPhil CS (see note) |

Oxford has one Bachelor and one DPhil row, stored as two institutions, so each of the 20 programmes has its own institution. Website and programme-page links come from `data/pilot-links.csv`.

## Why these programmes

- **One field.** Computer science and its close variants (EECS, data science, computing). The same requirement types recur, so the template is tested on comparable programmes, and the evaluation can compare programmes with each other.
- **All three levels.** Bachelor, Master and PhD have different requirement sets (see the template); the pilot has to exercise each.
- **Bolashak relevance.** Every university is on the Bolashak 2024-2026 list (list numbers in the sheet), which is the audience the demo addresses.
- **Public English-language sources.** The programme pages, admissions checklists and fee pages are in English, so a requirement can be traced to a source and a date.
- **Mixed data quality on purpose.** The sheet contains missing values, conflicts between sources (Berkeley deadline, Toronto tuition, Imperial language scores) and aggregator-only values. These are the cases the Verified, Unverified, Stale, Missing and Conflict statuses exist for.

## Kazakhstan and the fallback

The brief asks for programmes in Kazakhstan and abroad. **None of the 20 rows is in Kazakhstan**: the sheet's notes say Nazarbayev University, KazNU, ENU, Satbayev and KBTU were replaced by foreign programmes because their data was not collected. This is a gap against the task text, to be agreed with the supervisor. Fallback agreed in the task: 10 Master programmes. Eight of the 20 are already Master programmes, so the fallback list can be taken from them (add two more Master programmes, or two from Kazakhstan, if it is used).

## Programme template

The template is `src/frontend/lib/data/programme-template.json`. Every programme gets one record for each item expected for its level, plus an application deadline. A requirement that has no source-backed value is stored as **Missing**, not omitted, so the applicant sees what is unknown and the eligibility result stays "unknown" rather than guessing.

| Requirement type | Bachelor | Master | PhD |
|---|---|---|---|
| `degree_required` | Secondary education | Bachelor's degree | Bachelor's or Master's degree |
| `gpa_min` | yes | yes | yes |
| `language_min` (IELTS) | yes | yes | yes |
| `language_min` (TOEFL) | yes | yes | yes |
| `exam_required` | admissions test | GRE or other | GRE or other |
| `work_experience_min` | no | no | research experience |
| `documents_ready` | yes | yes | yes |
| Application deadline (`deadlines`) | yes | yes | yes |

The kinds are those of the backend `requirements` table. Further items (funding, references) are not part of the matching model and stay in the notes of the sheet.

## How statuses are set

Every sheet row is "Partially verified", and many cells are free text or come from aggregators (Tier 3). Under the project rule only a Tier 1 source can make a record Verified, so the import does **not** turn any cell into a value:

- every requirement and deadline is stored as **Missing** with no value and no source;
- where the sheet says *Conflict* (Berkeley deadline; Imperial IELTS and TOEFL) the record is stored as **Conflict**, with the sheet text as the note;
- the collected text stays in `pilot-programmes.json` and the CSV for the reviewers, who confirm each value from the official page in the administrator queue.

## Open points

- No Kazakhstan programme (see above).
- Oxford appears twice (Bachelor and DPhil), as the sheet notes; it is two institution records, undergraduate and graduate.
- Verification dates in the sheet are "25 дек. 2026" and are not copied into records until a value is confirmed.

## Official values (DIP-54)

The values entered from official pages, their quotes and snapshots are described in [official-sources.md](official-sources.md). The statements above that every requirement and deadline is Missing describe the DIP-53 import; after DIP-54 the records that an official page states are `unverified` with a Tier 1 source.
