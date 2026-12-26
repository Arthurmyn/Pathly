# Second-member verification (DIP-55)

The 54 records entered from official pages (DIP-54) are re-checked by a team member who did not enter them. The values were extracted from the pages by an AI assistant (`enteredBy` in `official-records.json`), so any team member can be the reviewer, provided they really re-check each record against the page. The script refuses a log row whose reviewer is `enteredBy`.

## How to review

Fastest way: `python3 scripts/verification.py review "Your Name"` shows each record with its quote and asks confirmed / rejected / skip; it appends to the log. Open the page yourself before answering; the script only tells whether the quote is in the archived page. Corrections are written to the log by hand (below).

1. Open [checklist.md](checklist.md). For each record it lists the entered text, the quoted sentence, the page URL and the archived page.
2. Open the live page and the snapshot. Check that the page says what the record says (value, date, currency, cycle, programme and level).
3. Add one row per record to [log.csv](log.csv):

| Column | Content |
|---|---|
| `record_id` | the heading in the checklist, e.g. `P06:req:language_min:toefl` |
| `reviewer` | your name |
| `reviewed_at` | `YYYY-MM-DD` |
| `decision` | `confirmed`, `corrected` or `rejected` |
| `corrected_text`, `corrected_value`, `corrected_quote` | only for `corrected`: the right text, the value (JSON for a requirement, `YYYY-MM-DD` for a deadline) and the sentence of the archived page |
| `comment` | what was wrong or why it was rejected |

   Items the page does not state are Missing; if you find the value on the page, add a record to `official-records.json` first.
4. From `src/frontend` run `python3 scripts/verification.py apply`, then `python3 scripts/import_pilot_programmes.py ../../docs/data/pilot-programmes.csv` and `python3 scripts/verification.py report`. Commit the log, the records, the catalogue and the report.

## What the decisions do

- **confirmed**: Unverified becomes Verified, with the review date and a validity window (180 days; a deadline is valid until the end of its admission cycle, 31 August). Stale, Conflict and Missing records keep their status.
- **corrected**: the record takes the corrected text, value and quote (the quote must be in the archived page) and becomes Verified.
- **rejected**: the page does not support the record. It becomes Missing and its value is removed.

The log is append-only: a later row for the same record replaces the earlier one in the result, and the earlier row stays as history. A record whose page could not be archived cannot become Verified.

The **correction rate** is (corrected + rejected) / reviewed. It is written to [report.md](report.md) by the `report` command. It is 0 reviewed so far: the review itself has not been done.
