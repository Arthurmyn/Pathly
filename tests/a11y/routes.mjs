/** Routes the audit visits and what the mocked API answers when it is "ready". */

export const ROUTES = [
  { path: "/" },
  { path: "/how-it-works" },
  { path: "/privacy" },
  { path: "/programs" },
  { path: "/programs/p1", noReady: false },
  { path: "/programs/missing" },
  { path: "/institutions" },
  { path: "/institutions/stanford-university" },
  { path: "/specialities" },
  { path: "/specialities/1-1" },
  { path: "/login" },
  { path: "/register" },
  { path: "/app", role: "applicant" },
  { path: "/app/profile", role: "applicant" },
  { path: "/app/onboarding", role: "applicant" },
  { path: "/app/applications", role: "applicant" },
  { path: "/app/applications/p1", role: "applicant" },
  { path: "/app/roadmap", role: "applicant" },
  { path: "/app/advisor", role: "applicant" },
  { path: "/app/settings", role: "applicant" },
  { path: "/admin", role: "admin" },
  { path: "/admin/queue", role: "admin" },
  { path: "/admin/programmes", role: "admin" },
  { path: "/admin/programmes/1", role: "admin" },
  { path: "/admin/requirements/1", role: "admin" },
  { path: "/admin/users", role: "admin" },
  { path: "/admin/audit-log", role: "admin" },
];

const source = { url: "https://example.edu/admissions", title: "Admissions page", tier: 1 };
const programme = {
  id: 1, slug: "p1", name: "MSc Data Science", level: "master", field: "Computer Science", language: "English", format: "on_campus",
  official_url: "https://example.edu/msc", requirements_total: 2, requirements_verified: 1, application_deadline: null,
  university: { id: 10, name: "Example University", country: "UK", website_url: "https://example.edu" },
};
const requirements = [
  { id: 11, kind: "gpa_min", label: "Minimum GPA", operator: "gte", value: 3, test: null, section_min: null, unit: "GPA, 4.0 scale", pathway: "Standard", status: "verified", verified_at: "2026-12-01", valid_until: "2027-06-01", conflict_note: null, source },
  { id: 12, kind: "language_min", label: "IELTS minimum", operator: "gte", value: null, test: "ielts", section_min: null, unit: null, pathway: "Standard", status: "missing", verified_at: null, valid_until: null, conflict_note: null, source },
];
const app = { id: 7, status: "preparing", next_statuses: ["submitted", "withdrawn"], created_at: "2026-12-01T00:00:00Z", status_changed_at: "2026-12-01T00:00:00Z", programme: { id: 1, slug: "p1", name: "MSc Data Science", level: "master", university: "Example University", country: "UK", official_url: "https://example.edu/msc" } };
const task = (id, key, extra = {}) => ({ id, key, title: `Task ${key}`, reason: `Because of ${key}`, type: "action", offset_days: 30, due_date: "2027-01-15", date_status: "dated", asap: false, done: false, kept: false, gap_requirement_id: null, depends_on: [], ...extra });

/** Fixtures by "METHOD /path" or "/path". `ready` false gives the empty answers. */
export function FIXTURES(ready) {
  const page = (items) => ({ items: ready ? items : [], total: ready ? items.length : 0 });
  return {
    "/programs": page([programme]),
    "/programs/1": { ...programme, deadlines: [], requirements },
    "/applications": ready ? [app] : [],
    "/applications/7/roadmap": { application_id: 7, roadmap_id: 1, version: 1, generated_on: "2026-12-28", deadline_id: null, total: 2, done: 0, tasks: [task(1, "a"), task(2, "b", { depends_on: [1] })] },
    "/applications/7/eligibility": {
      application_id: 7, programme: { id: 1, slug: "p1", name: "MSc Data Science" }, evaluated_on: "2026-12-28", profile_saved: true,
      summary: { total: 1, met: 0, not_met: 0, pending: 0, unknown: 1, all_met: false, gaps: [] },
      results: [{ requirement_id: 12, kind: "language_min", label: "IELTS minimum", pathway: "Standard", outcome: "unknown", rule: "IELTS at least 6.5", applicant_value: "not in your profile", profile_has_value: false, explanation: "No IELTS in the profile", source, verification: { status: "missing", verified_at: null, valid_until: null, text: "No value stored" }, gap_reason: "record_missing" }],
    },
    "/applications/7/checklist": { application_id: 7, programme_id: 1, total: 2, done: 1, items: [{ key: "req-11", kind: "requirement", label: "Minimum GPA", detail: "GPA at least 3.0", to_verify: false, done: true, requirement_id: 11 }, { key: "doc-cv", kind: "document", label: "CV", detail: "Always asked for", to_verify: false, done: false }] },
    "/reminder-settings": { email_enabled: true, offsets_days: [7, 3, 1], saved: ready },
    "/profile": ready ? { updated_at: "2026-12-01T00:00:00Z", degree: "bachelor", gpa: { value: 3.4, scale: 4 }, target_countries: ["UK"], language_tests: [] } : { updated_at: null },
    "/onboarding/draft": ready ? { status: "open", messages: [], proposal: null } : { status: "none", messages: [], proposal: null },
    "/advisor/conversations": [],
    "/admin/queue": { items: ready ? [] : [], total: 0, counts: {} },
    "/admin/programmes": page([{ id: 1, university_id: 10, slug: "p1", name: "MSc Data Science", level: "master", field: "Computer Science", language: "English", format: "on_campus", official_url: "https://example.edu/msc" }]),
    "/admin/universities": page([{ id: 10, name: "Example University", country: "UK", website_url: "https://example.edu" }]),
    "/admin/sources": page([{ id: 1, url: source.url, title: source.title, tier: 1 }]),
    "/admin/users": page([{ id: 1, email: "applicant@example.com", role: "applicant", created_at: "2026-12-01T00:00:00Z" }]),
  };
}
