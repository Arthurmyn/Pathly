/**
 * Onboarding chat on the API (DIP-59): the parts without React.
 *
 * The language model only proposes values (`POST /onboarding/extract`); the backend validates them,
 * keeps them in a draft and asks fixed follow-up questions. The applicant checks and edits the
 * proposal and confirms it (`POST /onboarding/draft/confirm`); only then is it the profile.
 */
import { ApiError, NETWORK_ERROR } from "./api/client";
import type { components } from "./api/schema";
import { i18nFor, type I18n } from "./i18n/store";
import type { ApiProfile } from "./profile-api";
import { labelOf, listText, profileErrorText } from "./profile-messages";

const EN = i18nFor("en");

export type Draft = components["schemas"]["DraftOut"];

/** Longest message the API reads (MAX_TEXT of the backend). */
export const MAX_MESSAGE = 4000;
type Key = keyof ApiProfile;

/** Fields a proposal needs before it can be confirmed; the same list as the backend's REQUIRED_FIELDS. */
export const REQUIRED_FIELDS = ["current_degree", "target_level", "field", "target_countries", "gpa", "language_tests", "intake"] as const;

const empty = (v: unknown) => v == null || v === "" || (Array.isArray(v) && v.length === 0);

export function missingRequired(p: ApiProfile): string[] {
  return REQUIRED_FIELDS.filter((f) => empty(p[f]));
}

const same = (a: unknown, b: unknown) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);

/**
 * The applicant's own edits after a new extraction. An edit stays unless the new message changed
 * that field: then the newest statement wins.
 */
export function keepEdits(before: ApiProfile, after: ApiProfile, edits: Partial<ApiProfile>): Partial<ApiProfile> {
  const kept: Partial<ApiProfile> = {};
  for (const key of Object.keys(edits) as Key[]) {
    if (same(before[key], after[key])) (kept as Record<Key, unknown>)[key] = edits[key];
  }
  return kept;
}

/** A short text for one field of the API's profile; null when it is empty. */
export function valueText(field: Key, p: ApiProfile, t: I18n = EN): string | null {
  const v = p[field];
  if (empty(v)) return null;
  const m = t.m.profile;
  const pick = (map: Record<string, string>, key: string) => map[key] ?? String(v);
  switch (field) {
    case "current_degree":
      return pick(m.degree, p.current_degree!);
    case "target_level":
      return pick(t.m.level, p.target_level!);
    case "target_countries":
      return p.target_countries!.join(", ");
    case "gpa":
      return `${p.gpa!.value} / ${p.gpa!.scale}`;
    case "language_tests":
      return p.language_tests!
        .map((x) => {
          const name = x.test.toUpperCase();
          if (x.score == null) return t.f(m.planned, { test: name });
          return x.planned ? t.f(m.retake, { test: name, score: x.score }) : `${name} ${x.score}`;
        })
        .join(", ");
    case "exams":
      return p.exams!.map((e) => t.f(e.state === "passed" ? m.examTaken : m.examPlanned, { name: e.name })).join(", ");
    case "work_years":
      return t.p(p.work_years!, m.years);
    case "work_field":
      return pick(m.work, p.work_field!);
    case "funding":
      return pick(m.funding, p.funding!);
    case "documents_ready":
      return p.documents_ready ? m.ready : m.notReady;
    case "budget_usd":
      return `$${p.budget_usd!.toLocaleString(t.locale === "en" ? "en-US" : t.locale)}`;
    default:
      return String(v);
  }
}

/** The assistant's answer to one message: what it read, what it could not use, and what it asks next. */
export function extractionReply(before: ApiProfile, draft: Draft, t: I18n = EN): string {
  const o = t.m.onboarding;
  const changed = (Object.keys(draft.proposal) as Key[]).filter((k) => !same(before[k], draft.proposal[k]) && valueText(k, draft.proposal, t) != null);
  const parts: string[] = [];
  if (changed.length) parts.push(t.f(o.added, { items: changed.map((k) => `${labelOf(k, t)}: ${valueText(k, draft.proposal, t)}`).join("; ") }));
  if (draft.rejected.length) {
    // The reasons and the follow-up questions come from the API and stay in its language.
    parts.push(t.f(o.couldNotUse, { items: listText(draft.rejected.map((r) => `${labelOf(r.field, t)} (${r.reason})`), t) }));
  }
  if (!changed.length && !draft.rejected.length) parts.push(o.nothingNew);
  if (draft.questions.length) parts.push(draft.questions.map((q) => q.question).join(" "));
  else parts.push(o.ready);
  return parts.join(" ");
}

/** The first message of the chat: an opening, then the questions the draft still has. */
export function openingMessage(draft: Draft, t: I18n = EN): string {
  const ask = draft.questions.length ? draft.questions.map((q) => q.question).join(" ") : t.m.onboarding.alreadyReady;
  return t.f(t.m.onboarding.opening, { ask });
}

export interface ExtractionFailure {
  text: string;
  /** The AI part cannot help right now: offer to fill in the profile by hand. */
  manual: boolean;
}

/** What the chat says when a message could not be read; a model failure leads to manual entry. */
export function extractionFailure(error: unknown, t: I18n = EN): ExtractionFailure {
  const o = t.m.onboarding;
  // A database outage is not the model's fault and the manual form could not save either.
  if (
    !(error instanceof ApiError) ||
    error.code === NETWORK_ERROR ||
    error.code === "database_unavailable" ||
    ![429, 502, 503].includes(error.status)
  ) {
    return { text: profileErrorText(error, "read", t), manual: false };
  }
  // Our own hourly limit of extractions (the language model is not called).
  if (error.status === 429) {
    return { text: o.limit, manual: true };
  }
  switch (error.code) {
    case "invalid_output":
      return { text: o.invalidOutput, manual: true };
    case "refused":
      return { text: o.refused, manual: true };
    case "timeout":
    case "unavailable":
    case "rate_limited":
      return { text: o.busy, manual: true };
    default:
      return { text: o.unavailable, manual: true };
  }
}
