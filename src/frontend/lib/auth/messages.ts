/** What the log-in and sign-up form says when the API refuses (DIP-58). */
import { NETWORK_ERROR, type ApiError } from "../api/client";
import { i18nFor, type I18n } from "../i18n/store";

export interface FormError {
  field: "email" | "password";
  text: string;
}

/** A message for the person, pointing at the field to fix. `error` is null for a bug in the page. */
export function authMessage(error: ApiError | null, mode: "login" | "register", t: I18n = i18nFor("en")): FormError {
  const e = t.m.auth.errors;
  if (!error) return { field: "password", text: e.page };
  if (error.code === NETWORK_ERROR) return { field: "password", text: e.network };
  switch (error.status) {
    case 401:
      return { field: "password", text: e.credentials };
    case 409:
      return { field: "email", text: e.exists };
    case 422:
      return validation(error, mode, t);
    case 429:
      return {
        field: "password",
        text: error.retryAfter ? t.p(error.retryAfter, e.tooManyIn) : e.tooMany,
      };
    default:
      return { field: "password", text: error.status >= 500 ? e.down : error.message };
  }
}

/** FastAPI lists the invalid fields in `detail[].loc`; the API never echoes the submitted value. */
function validation(error: ApiError, mode: "login" | "register", t: I18n): FormError {
  const e = t.m.auth.errors;
  const fields = Array.isArray(error.detail)
    ? error.detail.map((d) => (Array.isArray((d as { loc?: unknown }).loc) ? (d as { loc: unknown[] }).loc.at(-1) : null))
    : [];
  if (fields.includes("email")) return { field: "email", text: e.email };
  if (fields.includes("password")) {
    return { field: "password", text: mode === "register" ? e.registerPassword : e.loginPassword };
  }
  return { field: "email", text: e.check };
}
