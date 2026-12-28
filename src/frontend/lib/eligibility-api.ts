/**
 * Eligibility report from the API (DIP-61): finds the applicant's application for a programme,
 * loads `GET /applications/{id}/eligibility` and maps it to what the view shows.
 */
import { api, type Client } from "./api/client";
import type { components } from "./api/schema";
import { fetchProgrammes } from "./catalogue-api";
import type { Outcome } from "./types";
import { i18nFor, type I18n } from "./i18n/store";

export type Report = components["schemas"]["EligibilityReport"];
type Result = components["schemas"]["RequirementResult"];
type Reason = NonNullable<Result["gap_reason"]>;

/** Why a requirement is not Met, in words for the applicant. */
export const REASON_TEXT: Record<Reason, string> = {
  requirement_not_met: "Your value is below what the programme asks.",
  planned_not_taken: "You plan to take it, but have no result yet.",
  profile_value_missing: "Your profile has no value for this requirement.",
  cannot_compare: "Your value cannot be compared with the requirement.",
  record_conflict: "Two sources disagree, so the requirement cannot be checked.",
  record_stale: "The record is out of date, so it cannot be checked.",
  record_unverified: "The record is not verified by an administrator yet, so it cannot be checked.",
  record_missing: "No value is stored for this requirement yet.",
};

export interface ResultRow {
  id: number;
  label: string;
  pathway: string;
  outcome: Outcome;
  rule: string;
  applicantValue: string;
  explanation: string;
  source: { url: string; title: string; tier: number };
  /** Verification date of the record, or null when it is not verified. */
  verifiedAt: string | null;
  validUntil: string | null;
  dataStatus: Result["verification"]["status"];
  verificationText: string;
  /** Only for Unknown: why the answer is unknown. */
  unknownReason: string | null;
}

export interface ReportView {
  applicationId: number;
  programmeName: string;
  evaluatedOn: string;
  profileSaved: boolean;
  counts: { total: number; met: number; not_met: number; pending: number; unknown: number };
  rows: ResultRow[];
}

export function toRow(r: Result): ResultRow {
  return {
    id: r.requirement_id,
    label: r.label,
    pathway: r.pathway,
    outcome: r.outcome,
    rule: r.rule,
    applicantValue: r.applicant_value,
    explanation: r.explanation,
    source: r.source,
    verifiedAt: r.verification.verified_at ?? null,
    validUntil: r.verification.valid_until ?? null,
    dataStatus: r.verification.status,
    verificationText: r.verification.text,
    unknownReason: r.outcome === "unknown" ? (r.gap_reason ? REASON_TEXT[r.gap_reason] : "The result could not be decided.") : null,
  };
}

export function toReportView(report: Report): ReportView {
  const { total, met, not_met, pending, unknown } = report.summary;
  return {
    applicationId: report.application_id,
    programmeName: report.programme.name,
    evaluatedOn: report.evaluated_on,
    profileSaved: report.profile_saved,
    counts: { total, met, not_met, pending, unknown },
    rows: report.results.map(toRow),
  };
}

/** The sentence under the counts. Never a percentage or a score. */
export function summarySentence(c: ReportView["counts"], { m, f }: I18n = i18nFor("en")): string {
  const w = m.report.counts;
  if (c.total === 0) return w.none;
  if (c.met === c.total) return f(w.allMet, { n: c.total });
  const parts = [f(w.metOf, { met: c.met, total: c.total })];
  if (c.not_met) parts.push(f(w.notMet, { n: c.not_met }));
  if (c.pending) parts.push(f(w.pending, { n: c.pending }));
  if (c.unknown) parts.push(f(w.unknown, { n: c.unknown }));
  return parts.join(", ") + ".";
}

/** The id of the applicant's application for the programme, or null when it is not shortlisted. */
export async function findApplicationId(slug: string, token: string, client: Client = api, signal?: AbortSignal): Promise<number | null> {
  const list = await client.request("get", "/applications", { token, query: {}, signal });
  return list.find((a) => a.programme.slug === slug)?.id ?? null;
}

/** Adds the programme to the shortlist and returns the new application's id. */
export async function shortlist(slug: string, token: string, client: Client = api, signal?: AbortSignal): Promise<number> {
  const entry = (await fetchProgrammes({}, client, signal)).find((e) => e.program.slug === slug);
  if (!entry) throw new Error("This programme is not in the catalogue.");
  const created = await client.request("post", "/applications", { token, body: { programme_id: entry.apiId }, signal });
  return created.id;
}

export async function fetchReport(applicationId: number, token: string, client: Client = api, signal?: AbortSignal): Promise<ReportView> {
  const report = await client.request("get", "/applications/{application_id}/eligibility", { token, path: { application_id: applicationId }, query: {}, signal });
  return toReportView(report);
}
