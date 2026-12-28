import { i18nFor, type I18n } from "./i18n/store";
import { effectiveStatus } from "./status";
import type { EligibilityResult, Outcome, Profile, Requirement } from "./types";

const EN = i18nFor("en");
const upper = (test: unknown) => String(test ?? "").toUpperCase();

/** Human-readable requirement, for example "GPA at least 3.0 / 4.0". */
export function describeRequired(req: Requirement, t: I18n = EN): string {
  if (req.value == null) return t.m.rules.notStored;
  return requiredText(req, t);
}

function requiredText(req: Requirement, { m, f }: I18n): string {
  const r = m.rules.required;
  switch (req.kind) {
    case "gpa_min":
      return f(r.gpa, { value: String(req.value) });
    case "language_min":
      return f(r.language, { test: upper(req.test), value: String(req.value) }) + (req.sectionMin != null ? f(r.section, { min: req.sectionMin }) : "");
    case "degree_required":
      return (req.value as string[]).map((d) => (m.profile.degree as Record<string, string>)[d] ?? d).join(m.rules.or);
    case "exam_required":
      return String(req.value);
    case "work_experience_min":
      return f(r.work, { value: String(req.value) });
    case "documents_ready":
      return r.documents;
  }
}

function ruleText(req: Requirement, { m, f }: I18n): string {
  const r = m.rules.rule;
  switch (req.kind) {
    case "gpa_min":
      return f(r.gpa, { value: String(req.value) });
    case "language_min":
      return f(r.language, { test: upper(req.test), value: String(req.value), section: req.sectionMin != null ? f(r.section, { min: req.sectionMin }) : "" });
    case "degree_required":
      return r.degree;
    case "exam_required":
      return f(r.exam, { exam: String(req.value) });
    case "work_experience_min":
      return f(r.work, { value: String(req.value) });
    case "documents_ready":
      return r.documents;
  }
}

/** What the profile says about this requirement, as text. */
function applicantText(req: Requirement, profile: Profile, { m, f }: I18n): string {
  const y = m.rules.you;
  switch (req.kind) {
    case "gpa_min":
      return profile.gpa == null ? y.none : `${profile.gpa} / ${profile.gpaScale}`;
    case "language_min": {
      const mine = profile.language[req.test as "ielts" | "toefl"];
      if (mine?.score != null) return `${upper(req.test)} ${mine.score}`;
      if (mine?.planned) return f(y.planned, { test: upper(req.test) });
      const other = (["ielts", "toefl"] as const).find((x) => x !== req.test && profile.language[x].score != null);
      return other ? f(y.otherTest, { test: other.toUpperCase(), score: String(profile.language[other].score) }) : y.noScore;
    }
    case "degree_required":
      return profile.currentDegree ? m.profile.degree[profile.currentDegree] : y.none;
    case "exam_required": {
      const e = profile.exams.find((x) => x.name === req.value);
      return e ? (e.state === "passed" ? y.taken : y.plannedExam) : y.notTaken;
    }
    case "work_experience_min":
      return profile.workYears == null ? y.none : f(y.years, { n: profile.workYears }) + (profile.workField === "other" ? y.notRelated : "");
    case "documents_ready":
      return profile.documentsReady == null ? y.none : profile.documentsReady ? y.ready : y.notReady;
  }
}

function compare(req: Requirement, profile: Profile, { m, f }: I18n): { outcome: Outcome; why: string } {
  const w = m.rules.why;
  const value = String(req.value);
  switch (req.kind) {
    case "gpa_min": {
      if (profile.gpa == null) return { outcome: "unknown", why: w.gpaNone };
      // Requirements are stored on a 4.0 scale; these browser rules, like the backend's stored
      // results (app/domain/eligibility.py), compare a GPA on that scale only.
      if (profile.gpaScale !== 4) return { outcome: "unknown", why: f(w.gpaScale, { scale: profile.gpaScale }) };
      return profile.gpa >= (req.value as number)
        ? { outcome: "met", why: f(w.gpaMet, { gpa: profile.gpa, value }) }
        : { outcome: "not_met", why: f(w.gpaLow, { gpa: profile.gpa, value }) };
    }
    case "language_min": {
      const key = req.test as "ielts" | "toefl";
      const mine = profile.language[key];
      const other = (["ielts", "toefl"] as const).find((x) => x !== key && profile.language[x].score != null);
      if (mine?.score != null) {
        if (mine.score < (req.value as number)) {
          return { outcome: "not_met", why: f(w.scoreLow, { score: mine.score, value }) };
        }
        if (req.sectionMin != null) {
          const min = req.sectionMin;
          const parts = Object.values(mine.sections);
          if (parts.some((x) => x == null)) {
            return { outcome: "unknown", why: f(w.sectionsMissing, { min }) };
          }
          const low = (Object.entries(mine.sections) as [keyof typeof mine.sections, number][]).filter(([, v]) => v < min);
          if (low.length > 0) {
            return { outcome: "not_met", why: f(w.sectionsLow, { sections: low.map(([k, v]) => `${m.profile.sections[k].toLowerCase()} (${v})`).join(", "), min }) };
          }
          return { outcome: "met", why: f(w.sectionsMet, { score: mine.score, min }) };
        }
        return { outcome: "met", why: f(w.scoreMet, { score: mine.score, value }) };
      }
      if (mine?.planned) {
        return { outcome: "pending", why: w.testPlanned };
      }
      if (other) {
        return { outcome: "unknown", why: f(w.otherTest, { mine: other.toUpperCase(), test: upper(req.test) }) };
      }
      return { outcome: "not_met", why: w.noTest };
    }
    case "degree_required": {
      if (!profile.currentDegree) return { outcome: "unknown", why: w.degreeNone };
      return (req.value as string[]).includes(profile.currentDegree)
        ? { outcome: "met", why: w.degreeMet }
        : { outcome: "not_met", why: w.degreeLow };
    }
    case "exam_required": {
      const e = profile.exams.find((x) => x.name === req.value);
      if (!e) return { outcome: "not_met", why: f(w.examNone, { exam: value }) };
      return e.state === "passed"
        ? { outcome: "met", why: f(w.examMet, { exam: value }) }
        : { outcome: "pending", why: f(w.examPlanned, { exam: value }) };
    }
    case "work_experience_min": {
      if (profile.workYears == null) return { outcome: "unknown", why: w.workNone };
      if (profile.workField == null) {
        return { outcome: "unknown", why: w.workField };
      }
      const counted = profile.workField === "other" ? 0 : profile.workYears;
      const note = profile.workField === "other" ? w.workNote : "";
      return counted >= (req.value as number)
        ? { outcome: "met", why: f(w.workMet, { n: counted, value }) }
        : { outcome: "not_met", why: f(w.workMet, { n: counted, value }) + note };
    }
    case "documents_ready": {
      if (profile.documentsReady == null) return { outcome: "unknown", why: w.docsNone };
      return profile.documentsReady
        ? { outcome: "met", why: w.docsMet }
        : { outcome: "not_met", why: w.docsLow };
    }
  }
}

/**
 * Deterministic, explainable matching (FR-08, NFR-04).
 * A requirement whose record is not Verified on the given date can only be Unknown.
 */
export function evaluateRequirement(profile: Profile, req: Requirement, today: string, t: I18n = EN): EligibilityResult {
  const status = effectiveStatus(req, today);
  const { m } = t;
  const base = {
    requirementId: req.id,
    label: req.label,
    pathway: req.pathway,
    status,
    requiredText: status === "missing" || req.value == null ? m.rules.notStored : requiredText(req, t),
    applicantText: applicantText(req, profile, t),
    rule: status === "missing" || req.value == null ? m.rules.noRule : ruleText(req, t),
    source: req.source,
    verifiedAt: req.verifiedAt,
  };

  if (status !== "verified") {
    const why: { [key: string]: string } = {
      stale: t.f(m.rules.why.stale, { date: t.date(req.validUntil) }),
      missing: m.rules.why.missing,
      conflict: req.conflictNote ?? m.rules.why.conflict,
      unverified: m.rules.why.unverified,
    };
    return { ...base, outcome: "unknown", explanation: why[status] };
  }

  const { outcome, why } = compare(req, profile, t);
  return { ...base, outcome, explanation: why };
}

export function evaluateProgram(profile: Profile, requirements: Requirement[], today: string, t: I18n = EN): EligibilityResult[] {
  return requirements.map((r) => evaluateRequirement(profile, r, today, t));
}

export interface Summary {
  met: number;
  not_met: number;
  pending: number;
  unknown: number;
  total: number;
  /** Honest one-line summary: never claims eligibility while anything is unknown. */
  sentence: string;
}

export function summarize(results: EligibilityResult[], t: I18n = EN): Summary {
  const w = t.m.rules.summary;
  const count = (o: Outcome) => results.filter((r) => r.outcome === o).length;
  const s = { met: count("met"), not_met: count("not_met"), pending: count("pending"), unknown: count("unknown"), total: results.length };
  let sentence: string;
  if (s.total === 0) sentence = w.none;
  else if (s.unknown > 0) sentence = t.p(s.unknown, w.unknown);
  else if (s.not_met > 0) sentence = t.p(s.not_met, w.notMet);
  else if (s.pending > 0) sentence = t.p(s.pending, w.pending);
  else sentence = w.met;
  return { ...s, sentence };
}
