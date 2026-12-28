import { daysBetween } from "./dates";
import { i18nFor, type I18n } from "./i18n/store";
import { completeness } from "./profile-fields";
import type { Settings } from "./settings";
import type { Profile } from "./types";
import { attentionCount, type WorkspaceCard } from "./workspace";

export interface Notice {
  id: string;
  kind: "profile" | "requirement" | "roadmap" | "deadline";
  title: string;
  text: string;
  href: string;
}

interface Input {
  profile: Profile;
  /** The applicant's applications as the API reports them. */
  cards: WorkspaceCard[];
  today: string;
  settings: Settings;
}

/** In-app notifications, derived from the profile and the API's applications. Each one respects the matching setting. */
export function buildNotices(i: Input, t: I18n = i18nFor("en")): Notice[] {
  const k = t.m.notices;
  const n = i.settings.notifications;
  const out: Notice[] = [];
  if (!n.inApp) return out;
  const { percent } = completeness(i.profile);

  if (percent < 100) {
    out.push({ id: "profile", kind: "profile", title: k.profileTitle, text: t.f(k.profileText, { n: percent }), href: "/app/profile" });
  }

  for (const c of i.cards) {
    if (n.requirementUpdates) {
      const bad = attentionCount(c);
      if (bad > 0) {
        out.push({ id: `req-${c.slug}-${bad}`, kind: "requirement", title: c.name, text: t.p(bad, k.requirements), href: `/programs/${c.slug}` });
      }
    }

    const deadline = c.plan?.deadline;
    if (deadline) {
      const left = daysBetween(i.today, deadline);
      const window = [...n.reminderDays].sort((a, b) => a - b).find((d) => left >= 0 && left <= d);
      if (window !== undefined) {
        out.push({ id: `deadline-${c.slug}-${window}`, kind: "deadline", title: t.f(t.p(left, k.deadlineIn), { name: c.name }), text: t.f(k.verifiedDeadline, { date: t.date(deadline) }), href: `/app/applications/${c.slug}` });
      }
    }

    if (n.roadmapReminders) {
      const soon = (c.plan?.tasks ?? []).filter(
        (x) => !x.done && x.dueDate && daysBetween(i.today, x.dueDate) >= 0 && daysBetween(i.today, x.dueDate) <= 14,
      );
      for (const task of soon.slice(0, 2)) {
        out.push({ id: `task-${c.slug}-${task.id}`, kind: "roadmap", title: task.title, text: t.f(k.due, { name: c.name, date: t.date(task.dueDate!) }), href: `/app/applications/${c.slug}` });
      }
    }
  }
  return out;
}
