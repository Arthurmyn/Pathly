/**
 * What the signed-in applicant's pages summarise (dashboard, notifications, the bell): each
 * application with its eligibility report and its plan, all read from the API.
 */
import { fetchReport, type ReportView } from "./eligibility-api";
import { fetchPlans, type Plan } from "./roadmap-api";
import { listApplications } from "./tracker-api";

export interface WorkspaceCard {
  slug: string;
  name: string;
  report: ReportView;
  plan: Plan | undefined;
}

/** Record statuses that need an administrator's attention before the applicant can rely on them. */
const ATTENTION = ["stale", "conflict", "missing"];

export async function loadWorkspace(token: string, signal?: AbortSignal): Promise<WorkspaceCard[]> {
  const apps = await listApplications(token, undefined, signal);
  const plans = await fetchPlans(token, undefined, signal);
  return Promise.all(
    apps.map(async (a) => ({
      slug: a.programme.slug,
      name: a.programme.name,
      report: await fetchReport(a.id, token, undefined, signal),
      plan: plans.find((p) => p.applicationId === a.id),
    })),
  );
}

/** Requirements of the application whose record is stale, in conflict or missing. */
export const attentionCount = (c: WorkspaceCard) => c.report.rows.filter((r) => ATTENTION.includes(r.dataStatus)).length;
