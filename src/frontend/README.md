# src/frontend

Next.js (App Router, TypeScript, Tailwind CSS) frontend of Pathly.

**Programmes pages (DIP-60):** `/programs` and `/programs/[slug]` read the catalogue from the API (`lib/catalogue-api.ts`, `lib/use-catalogue.ts`; base URL `NEXT_PUBLIC_API_URL`, default `http://localhost:8000`): filters by level, country and field are sent to `GET /programs`, a programme is `GET /programs/{id}` with every requirement's status, source link and verification date. They need the backend and a seeded database (`docker compose --profile seed run --rm seed` once the seed script is merged; see `docs/dataset.md`). The other pages still use the local data below.

**Eligibility view (DIP-61):** the Eligibility tab of `/app/applications/[slug]` (`components/eligibility-report.tsx`, `lib/eligibility-api.ts`) finds the applicant's application with `GET /applications`, loads `GET /applications/{id}/eligibility` and shows the counts of Met, Not met, Pending and Unknown and, for every requirement, the rule, the applicant's value, the source, the verification date and, for Unknown, the reason. A programme that is not shortlisted offers "Add to my shortlist" (`POST /applications`). The report is computed by the backend from the saved profile; the local demo evaluation is no longer used on this tab.

**Current state: no invented data.** The catalogue (`lib/catalogue.ts`, data in `lib/data/catalogue.json`) holds the 20 pilot programmes (see `docs/pilot-programmes.md`). Their requirements and deadlines are stored as Missing (or Conflict) until the team confirms a value from an official source. The invented records used by the tests are in `tests/frontend/fixtures.ts` and never reach the website. Sign-up, log-in and roles go through the backend API (DIP-58), and so do the profile and the AI onboarding (DIP-59) and the advisor chat (DIP-63, see below). The rest of the app (shortlist, roadmap progress, the administrator's edits) still keeps its state in the browser (`localStorage`) and does not call the backend yet. The eligibility rules, the status life cycle and the roadmap generation are real, tested code in `lib/`, so the demo behaves like the final product will; they still run in the browser on a copy of the profile. The institutions are the universities of the pilot programmes (`scripts/import_pilot_programmes.py`); the priority specialities come from the official Bolashak PDF.

## Run
Requires Node.js 22.12 or newer (Vitest 5 does not support older versions).
```
cd src/frontend
npm install
npm run dev          # http://localhost:3000
```
Sign-up and log-in need the backend (`docker compose up -d backend` from the repository root, see [src/backend/README.md](../backend/README.md)). The frontend calls it at `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`), read at build time; the backend must list the frontend's origin in `FRONTEND_ORIGIN` (default `http://localhost:3000`). On Vercel, set `NEXT_PUBLIC_API_URL` to the public API address and add the Vercel domain to the backend's `FRONTEND_ORIGIN`.

Production build: `npm run build && npm start`. Checks: `npm test` (unit tests), `npm run lint`, `npm run typecheck`. The unit tests are in [`tests/frontend/`](../../tests/frontend/).

Deployment: Vercel with the root directory set to `src/frontend` (framework preset Next.js).

## Try the demo
1. Open `/register` and create an account (an applicant), then fill in **Profile** or use **AI onboarding**.
2. Open a programme: every requirement shows its status, source and absolute verification date, and your result (Met, Not met, Pending, Unknown) with the rule behind it. A requirement that is not Verified is always Unknown.
3. **Create my roadmap** and open **Roadmap**: tasks are grouped by programme, ordered by dependencies and dated back from the verified deadline.
4. In **Settings**, under Developer tools, move **Today in the demo** to a later date and watch Verified records become Stale.
5. Log in as an administrator (registration always creates an applicant; to make one locally, register and then run `UPDATE users SET role = 'administrator' WHERE email = '...';` in the database): open the verification queue, open a record, enter its value as Unverified, choose a Tier 1 source and mark it Verified with a note; the record's verification log shows both changes. Add a programme and its requirements under Programmes.

## Structure
| Path | Content |
|---|---|
| `app/(public)/` | Home, how it works, programmes and specialities, institutions, privacy |
| `app/(auth)/` | Sign-up and log-in |
| `app/app/` | Applicant workspace: dashboard, roadmap, applications, profile, onboarding, advisor, settings |
| `app/admin/` | Administrator area: overview, verification queue, requirement editor with its log, programmes, audit log, users |
| `components/` | UI kit and screens |
| `lib/api/` | Typed API client (DIP-58): `openapi.json` (the backend's schema), `schema.ts` (types generated from it), `client.ts` |
| `lib/auth/` | Session (`session.ts`), sign-in state backed by the API (`store.ts`), form messages (`messages.ts`) |
| `lib/` (profile, DIP-59) | `profile-api.ts` (profile between the browser and the API), `profile-sync.ts` (loads `GET /profile`), `onboarding.ts` (onboarding chat without React), `profile-messages.ts` (error messages) |
| `lib/advisor.ts` (DIP-63) | Advisor chat without React: citation marks, refusal titles, records to request verification for, error messages |
| `lib/` | Domain logic: `status.ts`, `eligibility.ts`, `roadmap.ts`, `profile-fields.ts`, `notifications.ts`, `settings.ts`; `catalogue.ts` (the programme catalogue); `data/` (pilot programmes, programme template, Bolashak specialities, `catalogue.json`) |
| `scripts/` | `import_pilot_programmes.py` (pilot sheet to `catalogue.json`, no dependencies) and `import_bolashak_specialities.py` (priority specialities from the PDF; needs `pip install pymupdf`) |

## Design rules
The palette (blue accent over warm grays) and the Onest typeface are fixed by the team; colours are tokens in `app/globals.css` and the interface is light only. A status describes the data and an outcome describes the applicant; both are a dot and a label, and the dots differ by shape, so meaning never rests on colour alone. Unknown, Stale, Missing and Conflict are never styled as success. Dates are absolute.

## API client and sign-in (DIP-58)
- **Typed client.** `lib/api/openapi.json` is the backend's OpenAPI schema, written by `python -m app.jobs.export_openapi` in `src/backend`; `npm run api:types` generates `lib/api/schema.ts` from it with `openapi-typescript`. `api.request(method, path, options)` in `lib/api/client.ts` is typed by that schema: an unknown path, a missing path parameter or a wrong body is a type error, and the answer has the response's type. Errors become `ApiError` with the API's `code`, `message`, `request_id` and `Retry-After`; an unreachable API is `ApiError` with status 0. When the backend changes, run both commands; `tests/backend/test_export_openapi.py` fails until the committed schema matches the API.
- **Token.** After log-in or sign-up the token, its expiry and the account (id, e-mail, role) are kept in `sessionStorage` of the tab (`pathly-session-v1`). They are gone when the tab closes, they are not shared with other tabs, and they are not kept in `localStorage` or a cookie. The API reads the token only from the `Authorization` header, so another site cannot make the browser send it. On load, a stored session is checked with `GET /auth/me`: a deleted account, a changed role or an expired token signs the tab out. The session ends by itself 30 seconds before the token expires (30 minutes). There is no refresh token: after that, log in again. A script injected into the page could read `sessionStorage`; React escapes what it renders, and the token is short-lived.
- **Roles and guards.** The role comes from the API (`administrator` is `admin` in the interface). `RequireRole` sends a guest from `/app/*` or `/admin/*` to `/login?next=<page>` and back after log-in (`safeNext` accepts only pages of this site that the role may open). A signed-in account of the other role sees "This area is not available for your role". The guard only decides what the browser shows; the API answers 401 or 403 on every request.
- **Not yet:** the shortlist and roadmap screens still use the browser state, not the API (the profile and onboarding use the API since DIP-59, the advisor since DIP-63, the administrator panel since DIP-64). The settings page's "Delete my account and data" clears the browser and signs out; it does not call `DELETE /auth/me` yet.

## Profile and AI onboarding (DIP-59)
Scenario S1 (a new applicant creates a profile) runs on the API: sign up, describe your background in the chat, answer the follow-up questions, check and edit the extracted profile, confirm it.
- **Profile.** The API holds the profile. Every applicant page loads it once with `GET /profile` (`lib/profile-sync.ts`); the profile page shows a loading state and a retry, and saves with `PUT /profile`, which recomputes eligibility and roadmaps. `lib/profile-api.ts` maps it to the browser's `Profile`: the API's `field` is the field the applicant wants to study (`targetField`), and the GPA keeps its scale (4, 4.3, 5, 10, 20 or 100). A few fields exist only in the browser (educational programme, speciality of the current degree, work role, exam scores); they are never sent and the page says so. The browser's copy records the account it belongs to: another account never sees it, and signing out clears it. The browser's eligibility rules compare a GPA on the 4.0 scale only; another scale is Unknown there.
- **Onboarding chat.** Before the first message the page says that an AI language model reads the text, that it only proposes values, what is removed from the text first, and links the profile form for those who prefer not to use AI. Each message goes to `POST /onboarding/extract`; the reply says what was added, which values were refused and why, and asks the API's follow-up questions. The panel next to the chat shows the proposal for editing (`components/proposal-editor.tsx`) and marks the required fields still empty; an edit stays unless a later message changes the same field. "Confirm profile" sends the edited proposal to `POST /onboarding/draft/confirm`; only the confirmed profile is used for eligibility. "Start over" discards the draft.
- **Model errors and manual entry.** When the language model fails, is not configured or the hourly limit is reached (502, 503, 429), the chat says so in fixed words (no configuration details) and offers manual entry: the same panel can be filled in by hand and saved, or the profile form used. A failed call opens a draft too, so saving always confirms an open draft and falls back to `PUT /profile` only when there is none.
- **Tests.** `tests/frontend/profile-api.test.ts` (the mapping sends exactly the API's fields, checked against `openapi.json`), `profile-sync.test.ts`, `profile-messages.test.ts` and `onboarding.test.ts` (the required fields are checked against the backend's list).

**Roadmap (DIP-62):** `/app/roadmap` (`components/roadmap-view.tsx`, `lib/roadmap-api.ts`) reads `GET /applications` and `GET /applications/{id}/roadmap` and shows each plan in date order with the reason, the date (or that it waits for a verified deadline) and what a task waits for. Ticking a task calls `PATCH /roadmap/tasks/{id}`, then the plan is read again: a changed plan has a new version and new task ids, and the page says what was added or is no longer needed; tasks already done stay done. Scenario S2 (tick a task, see the recomputed plan) is covered by `tests/frontend/roadmap-api.test.ts` against a fake API and, for the backend side, by `tests/backend/test_roadmap_api.py`; there is no browser test yet.

## Advisor chat (DIP-63)
Scenario S3 (an applicant asks the advisor) runs on the API: ask about a requirement, read the answer and its source, ask a question without a verified source and get a refusal.
- **Asking.** The context is one of the applicant's shortlisted programmes; its catalogue slug is mapped to the API's id with `GET /programs` once per visit. Each question goes to `POST /advisor/ask` with that id and the conversation of the programme (one per programme while the page is open). A question is at most 500 characters, the backend's limit.
- **Answers.** `[C<id>]` marks in the answer become [1], [2] in the order of `sources`; each source shows its passage, a link to the official page, the tier, the verification date and the last valid day. Stale or Conflict records that were not used are listed under the answer.
- **Refusals.** A refusal shows the API's fixed text, a short title for its reason, the Stale or Conflict records it names and a link to the official page. When the reason is missing, outdated or conflicting data, "Request verification" marks the programme's records of the kinds asked about (records that are not Verified first). The request is kept in the browser and shown in the administrator's overview and queue there; the API has no endpoint for it yet. Off-topic questions, programmes outside the catalogue and answers that failed the citation check get no such offer.
- **Errors.** A failed model call (502, 503), the advisor's rate limit (429), an unknown programme (404), an ended session and no network each get a fixed sentence in the chat; nothing was stored. When the catalogue cannot be loaded, the chat says so and offers to try again.
- **Tests.** `tests/frontend/advisor.test.ts`.

## Administrator panel (DIP-64)
An administrator verifies a record and sees its log on the API (`lib/admin-api.ts`, `components/admin-*.tsx`, `components/requirement-editor.tsx`).
- **Queues.** `/admin/queue` reads `GET /admin/queue` (every page) and shows the Conflict, Stale, Missing and Unverified queues with the counts of the API, the value, the source and why each record is there, including a source page that changed. The overview shows the same counts and how many requirements are Verified today (`GET /programs`); the menu badge is the number of waiting records, read again on every page.
- **Status change.** `/admin/requirements/{id}` shows the record with its source (link and tier), dates and conflict note. The new status is chosen from the changes the backend allows (the same table as `app/domain/verification.py`, checked by a test); the page asks for what the backend requires before sending: a Tier 1 source and a value for Verified, a note for Conflict, a value when leaving Missing. An optional validity date can be given for Verified. `PATCH /admin/requirements/{id}/status` writes the change to the verification log; a refused change (409) shows the backend's reason.
- **Log.** The same page lists `GET /admin/requirements/{id}/log`, newest first: from and to status, date, administrator and note. The API has no combined log of all records, so the Audit log page points to the records.
- **Data management.** `/admin/programmes` lists the programmes and adds one (`POST /admin/programmes`; the slug follows the name). `/admin/programmes/{id}` edits it (`PATCH`), lists its requirements with their status and adds one (`POST /admin/programmes/{id}/requirements`: Unverified with a value, Missing without). A requirement's content and source are edited on its page (`PATCH /admin/requirements/{id}`); the backend then takes away its verification and logs it. A new source can be added from any source picker (`POST /admin/sources`).
- **Not yet.** Deadlines, universities and deleting records have API endpoints but no screens; verification requests from applicants are still kept in the applicant's browser and do not reach the administrator.
- **Tests.** `tests/frontend/admin-api.test.ts`.
