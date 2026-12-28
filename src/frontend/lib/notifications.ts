import { daysBetween } from "./dates";
import { i18nFor, type I18n } from "./i18n/store";
import { evaluateProgram } from "./eligibility";
import { completeness } from "./profile-fields";
import { getProgram } from "./catalogue";
import { generateRoadmap } from "./roadmap";
import type { Settings } from "./settings";
import { effectiveStatus } from "./status";
import type { Profile, Requirement } from "./types";

export interface Notice {
  id: string;
  kind: "profile" | "requirement" | "roadmap" | "deadline" | "verification";
  title: string;
  text: string;
  href: string;
}

interface Input {
  profile: Profile;
  shortlist: string[];
  today: string;
  done: { [slug: string]: string[] };
  requests: string[];
  settings: Settings;
  requirementsFor: (slug: string) => Requirement[];
}

/** In-app notifications, derived from the current state. Each one respects the matching setting. */
export function buildNotices(i: Input, t: I18n = i18nFor("en")): Notice[] {
  const k = t.m.notices;
  const n = i.settings.notifications;
  const out: Notice[] = [];
  if (!n.inApp) return out;
  const { percent } = completeness(i.profile);

  if (percent < 100) {
    out.push({ id: "profile", kind: "profile", title: k.profileTitle, text: t.f(k.profileText, { n: percent }), href: "/app/profile" });
  }

  for (const slug of i.shortlist) {
    const program = getProgram(slug);
    if (!program) continue;
    const reqs = i.requirementsFor(slug);

    if (n.requirementUpdates) {
      const bad = reqs.filter((r) => ["stale", "conflict", "missing"].includes(effectiveStatus(r, i.today))).length;
      if (bad > 0) {
        out.push({ id: `req-${slug}-${bad}`, kind: "requirement", title: program.name, text: t.p(bad, k.requirements), href: `/programs/${slug}` });
      }
    }

    if (effectiveStatus(program.deadline, i.today) === "verified" && program.deadline.date) {
      const left = daysBetween(i.today, program.deadline.date);
      const window = [...n.reminderDays].sort((a, b) => a - b).find((d) => left >= 0 && left <= d);
      if (window !== undefined) {
        out.push({ id: `deadline-${slug}-${window}`, kind: "deadline", title: t.f(t.p(left, k.deadlineIn), { name: program.name }), text: t.f(k.verifiedDeadline, { date: t.date(program.deadline.date) }), href: `/app/applications/${slug}` });
      }
    }

    if (n.roadmapReminders) {
      const results = evaluateProgram(i.profile, reqs, i.today, t);
      const done = i.done[slug] ?? [];
      const soon = generateRoadmap(program, reqs, results, i.today, t).filter(
        (t) => !done.includes(t.id) && t.dueDate && daysBetween(i.today, t.dueDate) >= 0 && daysBetween(i.today, t.dueDate) <= 14,
      );
      for (const task of soon.slice(0, 2)) {
        out.push({ id: `task-${slug}-${task.id}`, kind: "roadmap", title: task.title, text: t.f(k.due, { name: program.name, date: t.date(task.dueDate) }), href: `/app/applications/${slug}` });
      }
    }
  }

  for (const id of i.requests) {
    out.push({ id: `verify-${id}`, kind: "verification", title: k.requestedTitle, text: k.requestedText, href: "/app" });
  }
  return out;
}
