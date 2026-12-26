/**
 * The signed-in session (DIP-58): pure functions, no React and no browser globals, so they are
 * tested directly.
 *
 * Where the token lives: in `sessionStorage` of the tab, as `{token, expiresAt, user}`. Not in
 * `localStorage`, so it is gone when the tab closes and is not shared with other tabs or kept on
 * a shared computer; not in a cookie, because the API reads the token from the Authorization
 * header only (no cookie, so no cross-site request can use it). A script injected into the page
 * could still read it: the token is short-lived (30 minutes) and React escapes everything it
 * renders. The role shown in the interface comes from the API (`/auth/me`), never from the token.
 */
import type { components } from "../api/schema";

export type Role = "applicant" | "admin";

export interface SessionUser {
  id: number;
  email: string;
  role: Role;
}

export interface Session {
  token: string;
  /** Milliseconds since the epoch; a little before the token really expires. */
  expiresAt: number;
  user: SessionUser;
}

export const SESSION_KEY = "pathly-session-v1";
/** Treat a token as expired this long before it is, so a request does not race the expiry. */
export const EXPIRY_MARGIN_MS = 30_000;

/** The API's role name in the interface's terms; null for a role the interface does not know. */
export function roleFromApi(role: string): Role | null {
  if (role === "applicant") return "applicant";
  if (role === "administrator") return "admin";
  return null;
}

export function userFromApi(user: components["schemas"]["User"]): SessionUser | null {
  const role = roleFromApi(user.role);
  return role ? { id: user.id, email: user.email, role } : null;
}

export function sessionFromToken(response: components["schemas"]["TokenResponse"], now: number): Session | null {
  const user = userFromApi(response.user);
  if (!user || !response.access_token) return null;
  return { token: response.access_token, expiresAt: now + response.expires_in * 1000 - EXPIRY_MARGIN_MS, user };
}

export function isExpired(session: Session, now: number): boolean {
  return now >= session.expiresAt;
}

/** A stored session, or null when there is none, it is malformed or it has expired. */
export function parseSession(raw: string | null, now: number): Session | null {
  if (!raw) return null;
  try {
    const value = JSON.parse(raw) as Partial<Session> & { user?: Partial<SessionUser> };
    const user = value.user;
    if (
      typeof value.token !== "string" ||
      !value.token ||
      typeof value.expiresAt !== "number" ||
      !user ||
      typeof user.id !== "number" ||
      typeof user.email !== "string" ||
      (user.role !== "applicant" && user.role !== "admin")
    ) {
      return null;
    }
    const session: Session = { token: value.token, expiresAt: value.expiresAt, user: { id: user.id, email: user.email, role: user.role } };
    return isExpired(session, now) ? null : session;
  } catch {
    return null;
  }
}

/** The start page of each role. */
export function homeOf(role: Role): string {
  return role === "admin" ? "/admin" : "/app";
}

/**
 * Where to go after signing in: `next` if it is a page of this site that the role may open,
 * the role's start page otherwise. Refuses other sites (`//evil.example`, `https:`, `\`), so the
 * login page cannot be used to send someone elsewhere.
 */
export function safeNext(next: string | null | undefined, role: Role): string {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.includes("\\") || /[\u0000-\u001f]/.test(next)) {
    return homeOf(role);
  }
  const area = next.split(/[?#]/)[0];
  const isAdminArea = area === "/admin" || area.startsWith("/admin/");
  const isApplicantArea = area === "/app" || area.startsWith("/app/");
  if ((role === "admin" && isApplicantArea) || (role === "applicant" && isAdminArea)) return homeOf(role);
  if (area === "/login" || area === "/register") return homeOf(role);
  return next;
}
