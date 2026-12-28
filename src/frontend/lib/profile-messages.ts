/** What the profile and onboarding pages say when the API refuses (DIP-59). */
import { ApiError, NETWORK_ERROR } from "./api/client";
import type { Messages } from "./i18n/messages";
import { i18nFor, type I18n } from "./i18n/store";

const EN = i18nFor("en");

/** What failed, for the error sentence: "save" reads "save your profile". */
export type Doing = keyof Messages["profileErrors"]["doing"];

/** Name of one of the API's profile fields, as the pages show it. */
export function labelOf(field: string, t: I18n = EN): string {
  const labels: Record<string, string> = t.m.profile.fields;
  return labels[field] ?? field.replace(/_/g, " ");
}

/** "A, B and C". */
export function listText(items: string[], t: I18n = EN): string {
  return items.length <= 1 ? items.join("") : `${items.slice(0, -1).join(", ")} ${t.m.profile.and} ${items.at(-1)}`;
}

/** FastAPI lists invalid values in `detail[]` with the field in `loc` (the value itself is never echoed). */
function invalidValues(detail: unknown, t: I18n): string[] {
  if (!Array.isArray(detail)) return [];
  return detail.flatMap((d) => {
    const item = d as { loc?: unknown; msg?: unknown };
    const loc = Array.isArray(item.loc) ? item.loc.filter((x) => x !== "body" && x !== "profile") : [];
    const field = typeof loc[0] === "string" ? labelOf(loc[0], t) : t.m.profileErrors.aValue;
    // The reason comes from the API and stays in its language.
    const msg = typeof item.msg === "string" ? item.msg.replace(/^Value error, /, "") : t.m.profileErrors.notValid;
    return [`${field}: ${msg}`];
  });
}

/** Required fields a confirmation still lacks: `detail.missing` of a 422 from the confirm endpoint. */
export function missingFrom(error: unknown): string[] {
  if (!(error instanceof ApiError) || error.status !== 422) return [];
  const missing = (error.detail as { missing?: unknown } | null)?.missing;
  return Array.isArray(missing) ? missing.filter((m): m is string => typeof m === "string") : [];
}

/** "Still needed before you confirm: GPA and Intake." */
export function stillNeededText(fields: string[], t: I18n = EN): string {
  return t.f(t.m.profileErrors.stillNeeded, { fields: listText(fields.map((f) => labelOf(f, t)), t) });
}

/** A sentence for the person about what failed. */
export function profileErrorText(error: unknown, doing: Doing, t: I18n = EN): string {
  const e = t.m.profileErrors;
  const vars = { doing: e.doing[doing] };
  if (!(error instanceof ApiError)) return t.f(e.page, vars);
  if (error.code === NETWORK_ERROR) return t.f(e.network, vars);
  switch (error.status) {
    case 401:
      return e.session;
    case 403:
      return e.applicantsOnly;
    case 422: {
      const missing = missingFrom(error);
      if (missing.length) return stillNeededText(missing, t);
      const invalid = invalidValues(error.detail, t);
      return invalid.length ? t.f(e.correct, { items: invalid.join("; ") }) : t.f(e.could, { ...vars, message: error.message });
    }
    case 429:
      return error.retryAfter ? `${error.message.replace(/\.?$/, ".")} ${t.f(e.retryIn, { n: error.retryAfter })}` : error.message;
    default:
      return error.status >= 500 ? t.f(e.down, vars) : error.message;
  }
}
