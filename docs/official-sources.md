# Official-source records and snapshots (DIP-54)

Requirements, deadlines, fees, tuition, document lists and test policies of the 20 pilot programmes are entered from the university's own pages (Tier 1). Source: `src/frontend/lib/data/official-records.json`. `scripts/import_pilot_programmes.py` merges it into `catalogue.json`.

## What each record carries

- **Source**: URL, title, tier (always 1 here), retrieval date (2026-12-25) and the path of the archived page.
- **Quote**: the sentence of the page that states the value. `python3 src/frontend/scripts/snapshot_sources.py --verify` fails if a quote is not in the archived page, so no record says more than its page.
- **Status**: `unverified` for a value entered from an official page and waiting for an administrator, `stale` for a date of a past cycle (Princeton), `conflict` for the two sheet conflicts whose official page could not be archived (Berkeley deadline, Imperial IELTS/TOEFL), `missing` for everything the page does not state. No record is `verified`: that needs the administrator review of the queue, so a script cannot set it.

## Snapshots

`docs/snapshots/<ID>/main.html.gz` is the raw HTML of the programme page as retrieved, and `docs/snapshots/manifest.json` lists URL, HTTP status, date, size and SHA-256. Re-run `python3 src/frontend/scripts/snapshot_sources.py` to refresh them.

## Coverage

| Result | Programmes |
|---|---|
| Page archived, values entered | P01, P03, P05, P06, P07, P09, P10, P11, P12, P13, P15, P18 |
| Page archived, nothing usable on it (values stay Missing) | P08, P14, P17 |
| Page not archived: the site blocks scripted downloads (HTTP 403) or renders with JavaScript | P02, P04, P16, P19, P20 |

Entered: 9 deadlines (4 with an exact date), 18 requirement values (IELTS and TOEFL minimums, Berkeley GPA, degrees), 27 facts (fees, tuition, documents, GRE and English-test policy). A record can cite a second page of the programme (`page` in `official-records.json`): the university's English-language or admissions page, archived as `docs/snapshots/<ID>/<page>.html.gz`. Fetching skips pages already archived; `--refresh` replaces them.

## Gaps (to do next)

- The five blocked pages must be opened in a browser and saved.
- Most programme pages do not give GPA or language minimums, tuition or the deadline; those sit on separate admissions, fees or UCAS pages that are not yet archived. Each such record is Missing and says "Not stated on the checked official page."
- Where a page gives a deadline without the year (Columbia, Cornell, Yale, Purdue) the text is stored and the date is left empty, because a roadmap must not date a task from a guessed year.
- "GRE not required" and similar statements are stored as facts, not as a requirement, because the matching engine treats an exam requirement with a value as something the applicant must have taken.
