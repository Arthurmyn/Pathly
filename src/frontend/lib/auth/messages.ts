/** What the log-in and sign-up form says when the API refuses (DIP-58). */
import { NETWORK_ERROR, type ApiError } from "../api/client";

export interface FormError {
  field: "email" | "password";
  text: string;
}

/** A message for the person, pointing at the field to fix. `error` is null for a bug in the page. */
export function authMessage(error: ApiError | null, mode: "login" | "register"): FormError {
  if (!error) return { field: "password", text: "Something went wrong on this page. Reload it and try again." };
  if (error.code === NETWORK_ERROR) return { field: "password", text: "Cannot reach Pathly right now. Check your connection and try again." };
  switch (error.status) {
    case 401:
      return { field: "password", text: "Incorrect email or password." };
    case 409:
      return { field: "email", text: "An account with this email already exists. Log in instead." };
    case 422:
      return validation(error, mode);
    case 429:
      return {
        field: "password",
        text: error.retryAfter
          ? `Too many attempts. Try again in ${error.retryAfter} second${error.retryAfter === 1 ? "" : "s"}.`
          : "Too many attempts. Wait a minute and try again.",
      };
    default:
      return { field: "password", text: error.status >= 500 ? "Pathly is not available right now. Try again in a few minutes." : error.message };
  }
}

/** FastAPI lists the invalid fields in `detail[].loc`; the API never echoes the submitted value. */
function validation(error: ApiError, mode: "login" | "register"): FormError {
  const fields = Array.isArray(error.detail)
    ? error.detail.map((d) => (Array.isArray((d as { loc?: unknown }).loc) ? (d as { loc: unknown[] }).loc.at(-1) : null))
    : [];
  if (fields.includes("email")) return { field: "email", text: "Enter an email address like name@example.com." };
  if (fields.includes("password")) {
    return { field: "password", text: mode === "register" ? "Use a password of 8 to 128 characters." : "Enter your password (at most 128 characters)." };
  }
  return { field: "email", text: "Check the email and password and try again." };
}
