"use client";

import { useCallback, useEffect, useMemo, useSyncExternalStore, type ReactNode } from "react";
import { todayIso } from "@/lib/dates";
import { DEFAULT_SETTINGS, normalizeSettings, type Settings } from "@/lib/settings";
import type { Profile } from "@/lib/types";
import { api } from "@/lib/api/client";
import { authStore, useAuth } from "@/lib/auth/store";
import { fromApiProfile, type ApiProfile } from "@/lib/profile-api";
import { createProfileLoader, type ProfileLoadState } from "@/lib/profile-sync";
import type { SessionUser } from "@/lib/auth/session";

/** "guest" until the API confirms a session (DIP-58); then the role of the signed-in account. */
export type Role = "guest" | "applicant" | "admin";

const EMPTY_TEST: Profile["language"]["ielts"] = { score: null, planned: false, taken: false, sections: { listening: null, reading: null, writing: null, speaking: null } };

export const EMPTY_PROFILE: Profile = {
  currentDegree: null,
  programme: null,
  field: null,
  targetField: null,
  targetLevel: null,
  targetCountries: [],
  gpa: null,
  gpaScale: 4,
  language: { ielts: EMPTY_TEST, toefl: EMPTY_TEST },
  exams: [],
  workYears: null,
  workField: null,
  workRole: null,
  funding: null,
  intake: null,
  budgetUsd: null,
  documentsReady: null,
};

/** What this browser keeps for the visitor: preferences and the browser-only copy of the profile. Data about programmes is never kept here. */
interface BrowserState {
  /** The browser's copy of the profile of account `profileOwner` (DIP-59); the API holds the profile. */
  profile: Profile;
  profileOwner: number | null;
  settings: Settings;
  /** Ids of notifications the applicant has read. */
  seen: string[];
  /** Sidebar is collapsed to icons. */
  collapsed: boolean;
  registeredAt: string | null;
}

/** Older saves hold one test (`test`, `score`, `planned`); newer ones hold both. */
function migrateLanguage(saved: unknown): Profile["language"] {
  const l = (saved ?? {}) as { test?: "ielts" | "toefl" | null; score?: number | null; planned?: boolean; sections?: Profile["language"]["ielts"]["sections"]; ielts?: Partial<Profile["language"]["ielts"]>; toefl?: Partial<Profile["language"]["ielts"]> };
  const fill = (t?: Partial<Profile["language"]["ielts"]>) => ({ ...EMPTY_TEST, ...t, sections: { ...EMPTY_TEST.sections, ...t?.sections } });
  if (l.ielts || l.toefl) return { ielts: fill(l.ielts), toefl: fill(l.toefl) };
  const old = l.test ? { score: l.score ?? null, planned: l.planned ?? false, taken: !(l.planned ?? false), sections: l.sections } : undefined;
  return { ielts: fill(l.test === "ielts" ? old : undefined), toefl: fill(l.test === "toefl" ? old : undefined) };
}

const INITIAL: BrowserState = {
  profile: EMPTY_PROFILE,
  profileOwner: null,
  settings: DEFAULT_SETTINGS,
  seen: [],
  collapsed: false,
  registeredAt: null,
};

const STORAGE_KEY = "pathly-demo-v1";

interface Api extends BrowserState {
  /** Today in the visitor's time zone. */
  today: string;
  /** False on the server, during hydration and while the stored session is being checked. */
  ready: boolean;
  role: Role;
  /** The signed-in account, from the API; null for a guest. */
  account: SessionUser | null;
  signOut: () => void;
  /** Keep the profile the API returned (PUT /profile or a confirmed onboarding draft); the browser-only
   * fields come from `local` (the edited profile) or else from the browser's copy. */
  setServerProfile: (profile: ApiProfile, local?: Profile) => void;
  /** Forget everything this browser keeps (preferences, profile copy, read notifications). */
  clearBrowser: () => void;
  markSeen: (ids: string[]) => void;
  setCollapsed: (v: boolean) => void;
  updateSettings: <K extends keyof Settings>(section: K, patch: Partial<Settings[K]>) => void;
}

// A small external store backed by localStorage. useSyncExternalStore keeps server and first client render
// identical (INITIAL) and switches to the saved state after hydration, without setState inside an effect.
let current: BrowserState = INITIAL;
let loaded = false;
const listeners = new Set<() => void>();

function loadOnce() {
  if (loaded || typeof window === "undefined") return;
  loaded = true;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (raw) {
      // `role` of older saves is dropped: the role now comes from the API session only.
      const saved = JSON.parse(raw) as Partial<BrowserState>;
      // Older saved states miss newer profile fields; fill them from the empty profile.
      const old = saved.profile as (Partial<Profile> & { targetCountry?: string | null }) | undefined;
      const migrated = old && !old.targetCountries && old.targetCountry ? { targetCountries: [old.targetCountry] } : {};
      const lang = migrateLanguage(saved.profile?.language);
      const profile = { ...EMPTY_PROFILE, ...saved.profile, ...migrated, language: lang };
      // Only what the browser still keeps is read back; anything older (shortlist, edits, a demo date) is dropped.
      current = {
        ...INITIAL,
        profile,
        profileOwner: saved.profileOwner ?? null,
        settings: normalizeSettings(saved.settings),
        seen: saved.seen ?? [],
        collapsed: saved.collapsed ?? false,
        registeredAt: saved.registeredAt ?? null,
      };
    }
  } catch {
    /* storage can be blocked or corrupt; the demo still works without it */
  }
}

function update(fn: (s: BrowserState) => BrowserState) {
  loadOnce();
  current = fn(current);
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(current));
  } catch {
    /* ignore */
  }
  listeners.forEach((l) => l());
}

const subscribe = (cb: () => void) => {
  listeners.add(cb);
  return () => listeners.delete(cb);
};
const getSnapshot = () => {
  loadOnce();
  return current;
};
const getServerSnapshot = () => INITIAL;
const noopSubscribe = () => () => {};

/** The API's profile over the browser's copy; browser-only fields are kept for the same account only. */
function applyServerProfile(profile: ApiProfile, accountId: number, local?: Profile) {
  update((s) => {
    const base = local ?? (s.profileOwner === accountId ? s.profile : EMPTY_PROFILE);
    return { ...s, profile: fromApiProfile(profile, base), profileOwner: accountId };
  });
}

export const profileLoader = createProfileLoader({ client: api, apply: applyServerProfile });

/** Kept as a component so the layout does not change; the state lives in the external store above. */
export function AppStateProvider({ children }: { children: ReactNode }) {
  return <>{children}</>;
}

function buildApi(state: BrowserState, ready: boolean, account: SessionUser | null): Api {
  const today = todayIso();
  return {
    ...state,
    today,
    // Another account's copy (or one from before sign-in existed) is never shown.
    profile: account && state.profileOwner === account.id ? state.profile : EMPTY_PROFILE,
    registeredAt: state.registeredAt ?? (account ? today : null),
    ready,
    role: account?.role ?? "guest",
    account,
    signOut: () => {
      update((s) => ({ ...s, profile: EMPTY_PROFILE, profileOwner: null }));
      profileLoader.reset();
      authStore.signOut();
    },
    setServerProfile: (profile, local) => {
      if (account) applyServerProfile(profile, account.id, local);
    },
    clearBrowser: () => update(() => INITIAL),
    setCollapsed: (v) => update((s) => ({ ...s, collapsed: v })),
    markSeen: (ids) => update((s) => ({ ...s, seen: Array.from(new Set([...s.seen, ...ids])) })),
    updateSettings: (section, patch) => update((s) => ({ ...s, settings: { ...s.settings, [section]: { ...s.settings[section], ...patch } } })),
  };
}

export function useAppState(): Api {
  const state = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
  // ready is false on the server and during hydration, true afterwards
  const hydrated = useSyncExternalStore(noopSubscribe, () => true, () => false);
  const auth = useAuth();
  const ready = hydrated && auth.status !== "loading";
  const account = auth.session?.user ?? null;
  return useMemo(() => buildApi(state, ready, account), [state, ready, account]);
}

const IDLE_LOAD: ProfileLoadState = { accountId: null, status: "idle", error: null };
const idleLoad = () => IDLE_LOAD;

/** Loads the signed-in applicant's profile from the API once, and tells how that went. */
export function useServerProfile(): ProfileLoadState & { retry: () => void } {
  const { session } = useAuth();
  const token = session?.token ?? null;
  const applicantId = session?.user.role === "applicant" ? session.user.id : null;
  useEffect(() => {
    if (token && applicantId != null) profileLoader.ensure(token, applicantId);
  }, [token, applicantId]);
  const state = useSyncExternalStore(profileLoader.subscribe, profileLoader.getState, idleLoad);
  const retry = useCallback(() => {
    if (token && applicantId != null) profileLoader.retry(token, applicantId);
  }, [token, applicantId]);
  // Until the effect runs, a load for this account has not started yet.
  const mine = state.accountId === applicantId ? state : IDLE_LOAD;
  return useMemo(() => ({ ...mine, retry }), [mine, retry]);
}
