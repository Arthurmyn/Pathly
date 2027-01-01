/**
 * What the signed-in applicant's pages summarise (dashboard, notifications, the bell): each
 * application with its eligibility report and its plan, all read from the API.
 */
import { api, type Client } from "./api/client";
import { fetchReport, type ReportView } from "./eligibility-api";
import { plansOf, type Plan } from "./roadmap-api";
import { listApplications } from "./tracker-api";

export interface WorkspaceCard {
  slug: string;
  name: string;
  report: ReportView;
  plan: Plan | undefined;
}

/** Record statuses that need an administrator's attention before the applicant can rely on them. */
const ATTENTION = ["stale", "conflict", "missing"];

export async function loadWorkspace(token: string, client: Client = api, signal?: AbortSignal): Promise<WorkspaceCard[]> {
  const apps = await listApplications(token, client, signal);
  // Neither answer needs the other, so the plans and the reports are asked for at the same time.
  const [plans, reports] = await Promise.all([
    plansOf(apps, token, client, signal),
    Promise.all(apps.map((a) => fetchReport(a.id, token, client, signal))),
  ]);
  return apps.map((a, i) => ({
    slug: a.programme.slug,
    name: a.programme.name,
    report: reports[i],
    plan: plans.find((p) => p.applicationId === a.id),
  }));
}

/** Requirements of the application whose record is stale, in conflict or missing. */
export const attentionCount = (c: WorkspaceCard) => c.report.rows.filter((r) => ATTENTION.includes(r.dataStatus)).length;
