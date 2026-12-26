/**
 * The applicant profile between the browser and the API (DIP-59).
 *
 * The API stores the profile of `PUT /profile` (`ProfileIn`); the pages work with `Profile`. Most
 * fields match one to one. The differences:
 * - the API's `field` is the field the applicant wants to study, `targetField` here;
 * - language tests are a list in the API and one entry per test here;
 * - some fields exist only in the browser: the educational programme, the speciality of the current
 *   degree (`field` here), the work role, exam scores and "taken" for a test without a score. The
 *   API does not accept them (it rejects unknown keys), so they are never sent and are kept from the
 *   browser's copy when the profile comes back from the API.
 */
import type { components } from "./api/schema";
import type { IeltsSections, LanguageTest, Profile } from "./types";

export type ApiProfile = components["schemas"]["ProfileIn"];
type ApiLanguageTest = components["schemas"]["LanguageTest"];

const TESTS = ["ielts", "toefl"] as const;
const NO_SECTIONS: IeltsSections = { listening: null, reading: null, writing: null, speaking: null };
const NO_TEST: LanguageTest = { score: null, planned: false, taken: false, sections: NO_SECTIONS };

function text(value: string | null): string | null {
  const trimmed = value?.trim();
  return trimmed ? trimmed : null;
}

function languageTests(p: Profile): ApiLanguageTest[] {
  return TESTS.flatMap((test) => {
    const mine = p.language[test];
    // The API needs a score or a plan; "taken" without a score stays in the browser.
    if (mine.score == null && !mine.planned) return [];
    const hasSections = test === "ielts" && mine.score != null && Object.values(mine.sections).some((v) => v != null);
    return [{ test, score: mine.score, planned: mine.planned, sections: hasSections ? { ...mine.sections } : null }];
  });
}

/** The body of `PUT /profile` (and of a corrected onboarding proposal). */
export function toApiProfile(p: Profile): ApiProfile {
  return {
    current_degree: p.currentDegree,
    target_level: p.targetLevel,
    field: text(p.targetField),
    target_countries: [...p.targetCountries],
    gpa: p.gpa != null ? { value: p.gpa, scale: p.gpaScale } : null,
    language_tests: languageTests(p),
    exams: p.exams.map((e) => ({ name: e.name, state: e.state })),
    work_years: p.workYears,
    work_field: p.workField,
    funding: p.funding,
    documents_ready: p.documentsReady,
    intake: p.intake,
    budget_usd: p.budgetUsd != null ? Math.round(p.budgetUsd) : null,
  };
}

function languageFrom(api: ApiLanguageTest | undefined, before: LanguageTest): LanguageTest {
  if (!api) return before.taken && before.score == null ? before : NO_TEST;
  const s = api.sections;
  return {
    score: api.score ?? null,
    planned: api.planned,
    taken: api.score != null,
    sections: s ? { listening: s.listening ?? null, reading: s.reading ?? null, writing: s.writing ?? null, speaking: s.speaking ?? null } : NO_SECTIONS,
  };
}

/** The profile from the API, with the browser-only fields kept from `base`. */
export function fromApiProfile(api: ApiProfile, base: Profile): Profile {
  const tests = api.language_tests ?? [];
  return {
    ...base,
    currentDegree: api.current_degree ?? null,
    targetLevel: api.target_level ?? null,
    targetField: api.field ?? null,
    targetCountries: [...(api.target_countries ?? [])],
    gpa: api.gpa?.value ?? null,
    gpaScale: api.gpa?.scale ?? base.gpaScale,
    language: {
      ielts: languageFrom(tests.find((t) => t.test === "ielts"), base.language.ielts),
      toefl: languageFrom(tests.find((t) => t.test === "toefl"), base.language.toefl),
    },
    exams: (api.exams ?? []).map((e) => {
      if (e.state !== "passed") return { name: e.name, state: e.state };
      const before = base.exams.find((b) => b.name.toLowerCase() === e.name.toLowerCase());
      return { name: e.name, state: e.state, score: before?.score ?? null };
    }),
    workYears: api.work_years ?? null,
    workField: api.work_field ?? null,
    funding: api.funding ?? null,
    documentsReady: api.documents_ready ?? null,
    intake: api.intake ?? null,
    budgetUsd: api.budget_usd ?? null,
  };
}
