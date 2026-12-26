/**
 * Onboarding chat on the API (DIP-59): the parts without React.
 *
 * The language model only proposes values (`POST /onboarding/extract`); the backend validates them,
 * keeps them in a draft and asks fixed follow-up questions. The applicant checks and edits the
 * proposal and confirms it (`POST /onboarding/draft/confirm`); only then is it the profile.
 */
import { ApiError, NETWORK_ERROR } from "./api/client";
import type { components } from "./api/schema";
import type { ApiProfile } from "./profile-api";
import { labelOf, listText, profileErrorText } from "./profile-messages";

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

const DEGREE: { [k: string]: string } = { high_school: "High school", bachelor: "Bachelor's degree", master: "Master's degree" };
const LEVEL: { [k: string]: string } = { bachelor: "Bachelor's", master: "Master's", phd: "Doctoral / PhD" };
const WORK: { [k: string]: string } = { same: "same field", related: "related field", other: "other field" };
const FUNDING: { [k: string]: string } = { self: "Self-funded", scholarship: "Scholarship", unsure: "Not sure" };

/** A short text for one field of the API's profile; null when it is empty. */
export function valueText(field: Key, p: ApiProfile): string | null {
  const v = p[field];
  if (empty(v)) return null;
  switch (field) {
    case "current_degree":
      return DEGREE[p.current_degree!] ?? String(v);
    case "target_level":
      return LEVEL[p.target_level!] ?? String(v);
    case "target_countries":
      return p.target_countries!.join(", ");
    case "gpa":
      return `${p.gpa!.value} / ${p.gpa!.scale}`;
    case "language_tests":
      return p.language_tests!
        .map((t) => {
          const name = t.test.toUpperCase();
          if (t.score == null) return `${name} planned`;
          return t.planned ? `${name} ${t.score} (retake planned)` : `${name} ${t.score}`;
        })
        .join(", ");
    case "exams":
      return p.exams!.map((e) => `${e.name} ${e.state === "passed" ? "taken" : "planned"}`).join(", ");
    case "work_years":
      return `${p.work_years} year${p.work_years === 1 ? "" : "s"}`;
    case "work_field":
      return WORK[p.work_field!] ?? String(v);
    case "funding":
      return FUNDING[p.funding!] ?? String(v);
    case "documents_ready":
      return p.documents_ready ? "Ready" : "Not ready";
    case "budget_usd":
      return `$${p.budget_usd!.toLocaleString("en-US")}`;
    default:
      return String(v);
  }
}

/** The assistant's answer to one message: what it read, what it could not use, and what it asks next. */
export function extractionReply(before: ApiProfile, draft: Draft): string {
  const changed = (Object.keys(draft.proposal) as Key[]).filter((k) => !same(before[k], draft.proposal[k]) && valueText(k, draft.proposal) != null);
  const parts: string[] = [];
  if (changed.length) parts.push(`I added to your profile: ${changed.map((k) => `${labelOf(k)}: ${valueText(k, draft.proposal)}`).join("; ")}.`);
  if (draft.rejected.length) {
    parts.push(`I could not use ${listText(draft.rejected.map((r) => `${labelOf(r.field)} (${r.reason})`))}.`);
  }
  if (!changed.length && !draft.rejected.length) parts.push("I could not find new profile details in that message.");
  if (draft.questions.length) parts.push(draft.questions.map((q) => q.question).join(" "));
  else parts.push("Everything needed for matching is there. Check the profile on the right, correct anything that is wrong, and confirm it.");
  return parts.join(" ");
}

/** The first message of the chat: an opening, then the questions the draft still has. */
export function openingMessage(draft: Draft): string {
  const ask = draft.questions.length ? draft.questions.map((q) => q.question).join(" ") : "Your profile already has everything needed for matching; tell me if something changed.";
  return `Hi! Tell me in your own words about your studies, your grades and test scores, and what and where you want to study next. ${ask}`;
}

export interface ExtractionFailure {
  text: string;
  /** The AI part cannot help right now: offer to fill in the profile by hand. */
  manual: boolean;
}

/** What the chat says when a message could not be read; a model failure leads to manual entry. */
export function extractionFailure(error: unknown): ExtractionFailure {
  if (!(error instanceof ApiError) || error.code === NETWORK_ERROR || ![429, 502, 503].includes(error.status)) {
    return { text: profileErrorText(error, "read your message"), manual: false };
  }
  // Our own hourly limit of extractions (the language model is not called).
  if (error.status === 429) {
    return { text: "You have reached the limit of AI messages for this hour. Fill in your profile by hand, or try again later.", manual: true };
  }
  switch (error.code) {
    case "invalid_output":
      return { text: "I could not read that one. Try saying it differently, or fill in your profile by hand.", manual: true };
    case "refused":
      return { text: "The AI assistant could not process that message. Try saying it differently, or fill in your profile by hand.", manual: true };
    case "timeout":
    case "unavailable":
    case "rate_limited":
      return { text: "The AI assistant is not answering right now. Try again in a minute, or fill in your profile by hand.", manual: true };
    default:
      return { text: "The AI assistant is not available right now. You can fill in your profile by hand.", manual: true };
  }
}
