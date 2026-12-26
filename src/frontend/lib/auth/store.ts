/**
 * Sign-in state of the browser tab (DIP-58), backed by the API.
 *
 * `createAuthStore` holds the session and talks to the API; `authStore` is the one the app uses
 * and `useAuth` reads it in components. On the first read in the browser a stored session is
 * checked with `GET /auth/me`, so a deleted account, a changed role or a revoked secret signs the
 * tab out at once. The session also ends by itself when the token expires.
 */
import { useSyncExternalStore } from "react";
import { api, ApiError, NETWORK_ERROR, type Client } from "../api/client";
import { parseSession, SESSION_KEY, sessionFromToken, userFromApi, type Session } from "./session";

export type AuthStatus = "loading" | "guest" | "signed-in";

export interface AuthState {
  status: AuthStatus;
  session: Session | null;
}

export interface AuthStore {
  getState(): AuthState;
  subscribe(listener: () => void): () => void;
  /** Read the stored session and confirm it with the API; runs once. */
  start(): Promise<void>;
  logIn(email: string, password: string): Promise<Session>;
  register(email: string, password: string): Promise<Session>;
  signOut(): void;
}

interface Deps {
  client: Client;
  storage: () => Pick<Storage, "getItem" | "setItem" | "removeItem"> | null;
  now: () => number;
  setTimer: (fn: () => void, ms: number) => unknown;
  clearTimer: (timer: unknown) => void;
}

const LOADING: AuthState = { status: "loading", session: null };
const GUEST: AuthState = { status: "guest", session: null };
// setTimeout fires at once for delays above 2^31-1 ms; a token never lives that long anyway.
const MAX_TIMER_MS = 2_147_483_647;

export function createAuthStore(deps: Deps): AuthStore {
  let state: AuthState = LOADING;
  let started: Promise<void> | null = null;
  let timer: unknown = null;
  const listeners = new Set<() => void>();

  function set(next: AuthState) {
    state = next;
    listeners.forEach((l) => l());
  }

  function store(session: Session | null) {
    const storage = deps.storage();
    try {
      if (session) storage?.setItem(SESSION_KEY, JSON.stringify(session));
      else storage?.removeItem(SESSION_KEY);
    } catch {
      /* storage can be blocked; the session then lasts until the page is reloaded */
    }
  }

  function schedule(session: Session | null) {
    if (timer !== null) deps.clearTimer(timer);
    timer = null;
    if (session) timer = deps.setTimer(() => signOut(), Math.min(Math.max(session.expiresAt - deps.now(), 0), MAX_TIMER_MS));
  }

  function signIn(session: Session) {
    store(session);
    schedule(session);
    set({ status: "signed-in", session });
  }

  function signOut() {
    store(null);
    schedule(null);
    set(GUEST);
  }

  async function start() {
    let raw: string | null = null;
    try {
      raw = deps.storage()?.getItem(SESSION_KEY) ?? null;
    } catch {
      raw = null;
    }
    const saved = parseSession(raw, deps.now());
    if (!saved) {
      if (raw) store(null); // expired or malformed: do not keep it
      set(GUEST);
      return;
    }
    try {
      const user = userFromApi(await deps.client.request("get", "/auth/me", { token: saved.token }));
      if (!user) return signOut();
      signIn({ ...saved, user });
    } catch (error) {
      // Offline or the API is down: keep the session until it expires; the API decides anyway.
      if (error instanceof ApiError && error.code === NETWORK_ERROR) signIn(saved);
      else signOut();
    }
  }

  async function begin(path: "/auth/login" | "/auth/register", email: string, password: string) {
    const response = await deps.client.request("post", path, { body: { email, password } });
    const session = sessionFromToken(response, deps.now());
    if (!session) throw new ApiError(200, "unknown_role", "This account has a role the website does not support.");
    signIn(session);
    return session;
  }

  return {
    getState: () => state,
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    start() {
      started ??= start();
      return started;
    },
    logIn: (email, password) => begin("/auth/login", email, password),
    register: (email, password) => begin("/auth/register", email, password),
    signOut,
  };
}

export const authStore: AuthStore = createAuthStore({
  client: api,
  storage: () => (typeof window === "undefined" ? null : window.sessionStorage),
  now: () => Date.now(),
  setTimer: (fn, ms) => setTimeout(fn, ms),
  clearTimer: (t) => clearTimeout(t as ReturnType<typeof setTimeout>),
});

function subscribe(listener: () => void) {
  void authStore.start();
  return authStore.subscribe(listener);
}

/** The sign-in state; "loading" on the server and until the stored session has been checked. */
export function useAuth(): AuthState {
  return useSyncExternalStore(subscribe, authStore.getState, () => LOADING);
}

