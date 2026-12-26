"use client";

import { useCallback, useEffect, useMemo, useSyncExternalStore, type ReactNode } from "react";
import { DEMO_TODAY, addDays } from "@/lib/dates";
import { getRequirements, requirements as allRequirements } from "@/lib/catalogue";
import { DEFAULT_SETTINGS, normalizeSettings, type Settings } from "@/lib/settings";
import type { DataStatus, Profile, Requirement, Source } from "@/lib/types";
import { api } from "@/lib/api/client";
import { authStore, useAuth } from "@/lib/auth/store";
import { fromApiProfile, type ApiProfile } from "@/lib/profile-api";
import { createProfileLoader, type ProfileLoadState } from "@/lib/profile-sync";
import type { SessionUser } from "@/lib/auth/session";

/** "guest" until the API confirms a session (DIP-58); then the role of the signed-in account. */
export type Role = "guest" | "applicant" | "admin";

interface AuditEntry {
  id: number;
  at: string;
  requirementId: string;
  from: DataStatus;
  to: DataStatus;
  by: string;
  note: string;
}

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

interface DemoState {
  today: string;
  /** The browser's copy of the profile of account `profileOwner` (DIP-59); the API holds the profile. */
  profile: Profile;
  profileOwner: number | null;
  shortlist: string[];
  done: { [programSlug: string]: string[] };
  overrides: { [requirementId: string]: Partial<Requirement> };
  audit: AuditEntry[];
  /** Requirement ids for which an applicant asked an administrator to re-verify. */
  requests: string[];
  settings: Settings;
  /** Ids of notifications the applicant has read. */
  seen: string[];
  /** Sidebar is collapsed to icons. */
  collapsed: boolean;
  /** Programmes the applicant reports as enrolled in. */
  enrolled: string[];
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

const INITIAL: DemoState = {
  today: DEMO_TODAY,
  profile: EMPTY_PROFILE,
  profileOwner: null,
  shortlist: [],
  done: {},
  overrides: {},
  audit: [],
  requests: [],
  settings: DEFAULT_SETTINGS,
  seen: [],
  collapsed: false,
  enrolled: [],
  registeredAt: null,
};

const STORAGE_KEY = "pathly-demo-v1";

interface Api extends DemoState {
  /** False on the server, during hydration and while the stored session is being checked. */
  ready: boolean;
  role: Role;
  /** The signed-in account, from the API; null for a guest. */
  account: SessionUser | null;
  signOut: () => void;
  /** Keep the profile the API returned (PUT /profile or a confirmed onboarding draft); the browser-only
   * fields come from `local` (the edited profile) or else from the browser's copy. */
  setServerProfile: (profile: ApiProfile, local?: Profile) => void;
  setToday: (iso: string) => void;
  updateProfile: (patch: Partial<Profile>) => void;
  clearProfile: () => void;
  toggleShortlist: (slug: string) => void;
  toggleTask: (slug: string, taskId: string) => void;
  requirementsFor: (slug: string) => Requirement[];
  allRequirements: () => Requirement[];
  getRequirementById: (id: string) => Requirement | undefined;
  /** Administrator actions. They return an error message when the change is not allowed. */
  saveRequirement: (id: string, patch: { value: Requirement["value"]; source: Source | null; note: string }) => string | null;
  setRequirementStatus: (id: string, next: DataStatus, note: string) => string | null;
  requestVerification: (id: string) => void;
  resetDemo: () => void;
  markSeen: (ids: string[]) => void;
  setCollapsed: (v: boolean) => void;
  toggleEnrolled: (slug: string) => void;
  updateSettings: <K extends keyof Settings>(section: K, patch: Partial<Settings[K]>) => void;
}

// A small external store backed by localStorage. useSyncExternalStore keeps server and first client render
// identical (INITIAL) and switches to the saved state after hydration, without setState inside an effect.
let current: DemoState = INITIAL;
let loaded = false;
const listeners = new Set<() => void>();

function loadOnce() {
  if (loaded || typeof window === "undefined") return;
  loaded = true;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (raw) {
      // `role` of older saves is dropped: the role now comes from the API session only.
      const { role: _role, ...saved } = JSON.parse(raw) as Partial<DemoState> & { role?: unknown };
      void _role;
      // Older saved states miss newer profile fields; fill them from the empty profile.
      const old = saved.profile as (Partial<Profile> & { targetCountry?: string | null }) | undefined;
      const migrated = old && !old.targetCountries && old.targetCountry ? { targetCountries: [old.targetCountry] } : {};
      const lang = migrateLanguage(saved.profile?.language);
      const profile = { ...EMPTY_PROFILE, ...saved.profile, ...migrated, language: lang };
      current = { ...INITIAL, ...saved, profile, settings: normalizeSettings(saved.settings) };
    }
  } catch {
    /* storage can be blocked or corrupt; the demo still works without it */
  }
}

function update(fn: (s: DemoState) => DemoState) {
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

function writeStatus(s: DemoState, id: string, next: DataStatus, patch: Partial<Requirement>, note: string): DemoState {
  const current = { ...allRequirements.find((r) => r.id === id)!, ...s.overrides[id] };
  const entry: AuditEntry = {
    id: s.audit.length + 1,
    at: s.today,
    requirementId: id,
    from: current.status,
    to: next,
    by: "Administrator",
    note,
  };
  return {
    ...s,
    overrides: { ...s.overrides, [id]: { ...s.overrides[id], ...patch, status: next } },
    audit: [entry, ...s.audit],
  };
}

/** The API's profile over the browser's copy; browser-only fields are kept for the same account only. */
function applyServerProfile(profile: ApiProfile, accountId: number, local?: Profile) {
  update((s) => {
    const base = local ?? (s.profileOwner === accountId ? s.profile : EMPTY_PROFILE);
    return { ...s, profile: fromApiProfile(profile, base), profileOwner: accountId };
  });
}

export const profileLoader = createProfileLoader({ client: api, apply: applyServerProfile });

const merge = (overrides: DemoState["overrides"]) => (r: Requirement): Requirement => ({ ...r, ...overrides[r.id] });

/** Kept as a component so the layout does not change; the state lives in the external store above. */
export function AppStateProvider({ children }: { children: ReactNode }) {
  return <>{children}</>;
}

function buildApi(state: DemoState, ready: boolean, account: SessionUser | null): Api {
  const merged = merge(state.overrides);
  return {
    ...state,
    // Another account's copy (or one from before sign-in existed) is never shown.
    profile: account && state.profileOwner === account.id ? state.profile : EMPTY_PROFILE,
    registeredAt: state.registeredAt ?? (account ? state.today : null),
    ready,
    role: account?.role ?? "guest",
    account,
    signOut: () => {
      update((s) => ({ ...s, profile: EMPTY_PROFILE, profileOwner: null, done: {} }));
      profileLoader.reset();
      authStore.signOut();
    },
    setServerProfile: (profile, local) => {
      if (account) applyServerProfile(profile, account.id, local);
    },
    setToday: (iso) => update((s) => ({ ...s, today: iso })),
    updateProfile: (patch) => update((s) => ({ ...s, profile: { ...s.profile, ...patch } })),
    clearProfile: () => update((s) => ({ ...s, profile: EMPTY_PROFILE, done: {} })),
    toggleShortlist: (slug) =>
      update((s) => ({
        ...s,
        shortlist: s.shortlist.includes(slug) ? s.shortlist.filter((x) => x !== slug) : [...s.shortlist, slug],
      })),
    toggleTask: (slug, taskId) =>
      update((s) => {
        const list = s.done[slug] ?? [];
        return { ...s, done: { ...s.done, [slug]: list.includes(taskId) ? list.filter((x) => x !== taskId) : [...list, taskId] } };
      }),
    requirementsFor: (slug) => getRequirements(slug).map(merged),
    allRequirements: () => allRequirements.map(merged),
    getRequirementById: (id) => {
      const r = allRequirements.find((x) => x.id === id);
      return r ? merged(r) : undefined;
    },
    saveRequirement: (id, patch) => {
      if (patch.source && !/^https?:\/\//.test(patch.source.url)) return "The source URL must start with http:// or https://.";
      update((s) => writeStatus(s, id, "unverified", { value: patch.value, source: patch.source, verifiedAt: null, validUntil: null }, patch.note || "Value or source edited"));
      return null;
    },
    setRequirementStatus: (id, next, note) => {
      const r = allRequirements.find((x) => x.id === id);
      if (!r) return "Unknown requirement.";
      const cur = merged(r);
      if (next === "verified") {
        if (!cur.source) return "Add a source before verifying.";
        if (cur.source.tier !== 1) return "Only a Tier 1 source (official page or document) can produce Verified.";
        if (cur.value == null) return "Enter a value before verifying.";
        update((s) =>
          writeStatus(s, id, "verified", { verifiedAt: s.today, validUntil: addDays(s.today, 180), conflictNote: undefined }, note || "Verified against the official source"),
        );
        return null;
      }
      update((s) => writeStatus(s, id, next, next === "stale" ? { validUntil: addDays(s.today, -1) } : {}, note || `Marked ${next}`));
      return null;
    },
    requestVerification: (id) => update((s) => (s.requests.includes(id) ? s : { ...s, requests: [...s.requests, id] })),
    resetDemo: () => update(() => INITIAL),
    setCollapsed: (v) => update((s) => ({ ...s, collapsed: v })),
    toggleEnrolled: (slug) => update((s) => ({ ...s, enrolled: s.enrolled.includes(slug) ? s.enrolled.filter((x) => x !== slug) : [...s.enrolled, slug] })),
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
