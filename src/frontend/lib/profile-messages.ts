/** What the profile and onboarding pages say when the API refuses (DIP-59). */
import { ApiError, NETWORK_ERROR } from "./api/client";

/** Names of the API's profile fields, as the pages show them. */
export const API_FIELD_LABELS: { [field: string]: string } = {
  current_degree: "Current degree",
  target_level: "Target degree",
  field: "Field of study",
  target_countries: "Target countries",
  gpa: "GPA",
  language_tests: "Language test",
  exams: "Entrance exams",
  work_years: "Years of work",
  work_field: "Kind of work",
  funding: "Funding",
  documents_ready: "Documents ready",
  intake: "Intake",
  budget_usd: "Budget per year",
};

export const labelOf = (field: string) => API_FIELD_LABELS[field] ?? field.replace(/_/g, " ");

/** "A, B and C". */
export function listText(items: string[]): string {
  return items.length <= 1 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`;
}

/** FastAPI lists invalid values in `detail[]` with the field in `loc` (the value itself is never echoed). */
function invalidValues(detail: unknown): string[] {
  if (!Array.isArray(detail)) return [];
  return detail.flatMap((d) => {
    const item = d as { loc?: unknown; msg?: unknown };
    const loc = Array.isArray(item.loc) ? item.loc.filter((x) => x !== "body" && x !== "profile") : [];
    const field = typeof loc[0] === "string" ? labelOf(loc[0]) : "A value";
    const msg = typeof item.msg === "string" ? item.msg.replace(/^Value error, /, "") : "is not valid";
    return [`${field}: ${msg}`];
  });
}

/** Required fields a confirmation still lacks: `detail.missing` of a 422 from the confirm endpoint. */
export function missingFrom(error: unknown): string[] {
  if (!(error instanceof ApiError) || error.status !== 422) return [];
  const missing = (error.detail as { missing?: unknown } | null)?.missing;
  return Array.isArray(missing) ? missing.filter((m): m is string => typeof m === "string") : [];
}

/** A sentence for the person; `doing` is what failed, for example "save your profile". */
export function profileErrorText(error: unknown, doing: string): string {
  if (!(error instanceof ApiError)) return `Something went wrong on this page and we could not ${doing}. Reload the page and try again.`;
  if (error.code === NETWORK_ERROR) return `Cannot reach Pathly, so we could not ${doing}. Check your connection and try again.`;
  switch (error.status) {
    case 401:
      return "Your session has ended. Log in again to continue.";
    case 403:
      return "Only applicant accounts have a profile.";
    case 422: {
      const missing = missingFrom(error);
      if (missing.length) return `Still needed before you confirm: ${listText(missing.map(labelOf))}.`;
      const invalid = invalidValues(error.detail);
      return invalid.length ? `Please correct: ${invalid.join("; ")}.` : `We could not ${doing}: ${error.message}`;
    }
    case 429:
      return error.retryAfter ? `${error.message.replace(/\.?$/, ".")} Try again in ${error.retryAfter} seconds.` : error.message;
    default:
      return error.status >= 500 ? `Pathly could not ${doing} right now. Try again in a few minutes.` : error.message;
  }
}
