import { addDays } from "./dates";
import { i18nFor, type I18n } from "./i18n/store";
import { effectiveStatus } from "./status";
import type { EligibilityResult, Program, Requirement, RoadmapTask, TaskType } from "./types";

/**
 * Roadmap generation (FR-09): every gap becomes a task with a reason, ordered by date offsets from the
 * verified deadline D and by dependencies. A task is never dated after the deadline. When the deadline is
 * not Verified, no dates are invented: the first task is to verify the deadline and other tasks have no date.
 * A task whose planned date is already in the past is dated today (as soon as possible); it never moves past D.
 */
export function generateRoadmap(
  program: Program,
  requirements: Requirement[],
  results: EligibilityResult[],
  today: string,
  t: I18n = i18nFor("en"),
): RoadmapTask[] {
  const k = t.m.tasks;
  const deadlineStatus = effectiveStatus(program.deadline, today);
  const verifiedDate = deadlineStatus === "verified" ? program.deadline.date : null;
  // A deadline that has already passed cannot date any task; the applicant must check the next intake.
  const passed = verifiedDate !== null && verifiedDate < today;
  const deadline = passed ? null : verifiedDate;
  const tasks: RoadmapTask[] = [];

  const add = (
    id: string,
    title: string,
    reason: string,
    type: TaskType,
    gap: string | null,
    offsetDays: number,
    dependsOn: string[] = [],
  ) => {
    const planned = deadline ? addDays(deadline, -offsetDays) : null;
    const asap = planned !== null && planned < today;
    tasks.push({
      id,
      title,
      reason,
      type,
      gapRequirementId: gap,
      offsetDays,
      dueDate: asap ? today : planned,
      asap,
      dependsOn,
    });
  };

  if (passed) {
    add(
      "deadline-passed",
      k.nextIntake,
      t.f(k.passed, { date: program.deadline.date ?? "" }),
      "verify",
      null,
      365,
    );
  } else if (!deadline) {
    const why =
      deadlineStatus === "conflict"
        ? program.deadline.conflictNote ?? k.deadlineConflict
        : t.f(k.deadlineStatus, { status: t.m.status.label[deadlineStatus].toLowerCase() });
    add("verify-deadline", k.verifyDeadline, why, "verify", null, 365);
  }

  for (const r of results) {
    if (r.outcome === "met") continue;
    const req = requirements.find((x) => x.id === r.requirementId);
    if (!req) continue;
    const gap = r.requirementId;
    const label = r.label;

    if (r.outcome === "unknown") {
      if (r.status === "verified") {
        add(`profile-${gap}`, t.f(k.addProfile, { label }), r.explanation, "action", gap, 120);
      } else {
        add(`verify-${gap}`, t.f(k.verify, { label }), r.explanation, "verify", gap, 60);
      }
      continue;
    }

    const test = String(req.test ?? "").toUpperCase();
    switch (req.kind) {
      case "language_min": {
        if (r.outcome === "not_met") {
          add(`${gap}-register`, t.f(k.register, { test }), r.explanation, "action", gap, 150);
          add(`${gap}-take`, t.f(k.take, { test, value: String(req.value) }), r.explanation, "action", gap, 120, [`${gap}-register`]);
        } else {
          add(`${gap}-take`, t.f(k.take, { test, value: String(req.value) }), r.explanation, "action", gap, 120);
        }
        add(`${gap}-send`, t.f(k.send, { test }), t.f(k.neededFor, { label }), "action", gap, 60, [`${gap}-take`]);
        break;
      }
      case "exam_required": {
        if (r.outcome === "not_met") {
          add(`${gap}-register`, t.f(k.registerExam, { exam: String(req.value) }), r.explanation, "action", gap, 160);
          add(`${gap}-take`, t.f(k.takeExam, { exam: String(req.value) }), r.explanation, "action", gap, 110, [`${gap}-register`]);
        } else {
          add(`${gap}-take`, t.f(k.takeExam, { exam: String(req.value) }), r.explanation, "action", gap, 110);
        }
        break;
      }
      case "gpa_min":
        add(`${gap}-ask`, k.gpa, r.explanation, "action", gap, 90);
        break;
      case "degree_required":
        add(`${gap}-check`, k.degree, r.explanation, "action", gap, 90);
        break;
      case "work_experience_min":
        add(`${gap}-gain`, k.work, r.explanation, "action", gap, 90);
        break;
      case "documents_ready":
        add(`${gap}-prepare`, k.documents, r.explanation, "action", gap, 30);
        break;
    }
  }

  add(
    "submit",
    k.submit,
    k.submitWhy,
    "submit",
    null,
    3,
    tasks.map((x) => x.id),
  );

  // Earlier tasks first: larger offset means earlier. Dependencies always have a larger offset.
  return tasks.sort((a, b) => b.offsetDays - a.offsetDays);
}
