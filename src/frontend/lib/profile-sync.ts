/**
 * Loads the signed-in applicant's profile from the API (DIP-59).
 *
 * `GET /profile` runs once per account and page load; `retry` runs it again after an error. The
 * profile is handed to `apply`, which keeps the browser's copy for the pages that still compute in
 * the browser. An answer that arrives after the account changed is dropped, so one account's
 * profile never lands in another's copy.
 */
import { ApiError, NETWORK_ERROR, type Client } from "./api/client";
import type { ApiProfile } from "./profile-api";

export type ProfileLoadStatus = "idle" | "loading" | "loaded" | "error";

export interface ProfileLoadState {
  accountId: number | null;
  status: ProfileLoadStatus;
  error: ApiError | null;
}

export interface ProfileLoader {
  getState(): ProfileLoadState;
  subscribe(listener: () => void): () => void;
  /** Load the account's profile unless it is loaded, loading or failed already. */
  ensure(token: string, accountId: number): void;
  /** Load again, for example after an error. */
  retry(token: string, accountId: number): void;
  /** Forget the loaded account, for example after signing out. */
  reset(): void;
}

const IDLE: ProfileLoadState = { accountId: null, status: "idle", error: null };

export function createProfileLoader(deps: { client: Client; apply: (profile: ApiProfile, accountId: number) => void }): ProfileLoader {
  let state = IDLE;
  let ticket = 0;
  const listeners = new Set<() => void>();

  function set(next: ProfileLoadState) {
    state = next;
    listeners.forEach((l) => l());
  }

  function load(token: string, accountId: number) {
    const mine = ++ticket;
    set({ accountId, status: "loading", error: null });
    deps.client.request("get", "/profile", { token }).then(
      (profile) => {
        if (mine !== ticket) return;
        deps.apply(profile, accountId);
        set({ accountId, status: "loaded", error: null });
      },
      (error: unknown) => {
        if (mine !== ticket) return;
        const failure = error instanceof ApiError ? error : new ApiError(0, NETWORK_ERROR, "Cannot reach the Pathly API. Check your connection and try again.");
        set({ accountId, status: "error", error: failure });
      },
    );
  }

  return {
    getState: () => state,
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    ensure(token, accountId) {
      if (state.accountId === accountId && state.status !== "idle") return;
      load(token, accountId);
    },
    retry: load,
    reset() {
      ticket++;
      set(IDLE);
    },
  };
}
