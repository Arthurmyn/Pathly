import { describe, expect, it } from "vitest";
import { DEFAULT_SETTINGS } from "@/lib/settings";
import { buildNotices } from "@/lib/notifications";
import type { WorkspaceCard } from "@/lib/workspace";
import type { Profile } from "@/lib/types";
import { EMPTY_PROFILE } from "@/components/app-state";

const profile: Profile = EMPTY_PROFILE;
const card = (statuses: string[], plan?: Partial<NonNullable<WorkspaceCard["plan"]>>): WorkspaceCard =>
  ({
    slug: "p1",
    name: "MSc Data Science",
    report: { rows: statuses.map((dataStatus) => ({ dataStatus })) },
    plan: plan ? { deadline: null, tasks: [], ...plan } : undefined,
  }) as unknown as WorkspaceCard;

describe("buildNotices", () => {
  it("makes nothing from an empty list of applications, apart from the profile prompt", () => {
    const out = buildNotices({ profile, cards: [], today: "2026-12-28", settings: DEFAULT_SETTINGS });
    expect(out.every((n) => n.kind === "profile")).toBe(true);
  });

  it("flags requirements whose record is stale, in conflict or missing, as the API reports them", () => {
    const out = buildNotices({ profile, cards: [card(["verified", "stale", "missing"])], today: "2026-12-28", settings: DEFAULT_SETTINGS });
    expect(out.filter((n) => n.kind === "requirement")).toHaveLength(1);
  });

  it("reminds of a verified deadline only when the plan has one", () => {
    const none = buildNotices({ profile, cards: [card([], { deadline: null })], today: "2026-12-28", settings: DEFAULT_SETTINGS });
    expect(none.some((n) => n.kind === "deadline")).toBe(false);
    const soon = buildNotices({ profile, cards: [card([], { deadline: "2027-01-02" })], today: "2026-12-28", settings: { ...DEFAULT_SETTINGS, notifications: { ...DEFAULT_SETTINGS.notifications, reminderDays: [7] } } });
    expect(soon.some((n) => n.kind === "deadline")).toBe(true);
  });

  it("makes nothing when in-app notifications are off", () => {
    const settings = { ...DEFAULT_SETTINGS, notifications: { ...DEFAULT_SETTINGS.notifications, inApp: false } };
    expect(buildNotices({ profile, cards: [card(["stale"])], today: "2026-12-28", settings })).toEqual([]);
  });
});
