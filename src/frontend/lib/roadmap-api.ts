/**
 * Roadmaps from the API (DIP-62): one plan per application, tasks marked done with
 * `PATCH /roadmap/tasks/{id}`, and what a recomputation changed.
 */
import { api, type Client } from "./api/client";
import type { components } from "./api/schema";

type Roadmap = components["schemas"]["RoadmapOut"];
type Task = components["schemas"]["TaskOut"];
type Application = components["schemas"]["ApplicationOut"];

export interface PlanTask {
  id: number;
  key: string | null;
  title: string;
  reason: string;
  type: Task["type"];
  /** null while the deadline is not verified: no date is invented */
  dueDate: string | null;
  asap: boolean;
  done: boolean;
  /** Done earlier and no longer asked for by the current plan */
  kept: boolean;
  dependsOn: number[];
  /** Titles of the tasks that are not done yet and come first */
  blockedBy: string[];
}

export interface Plan {
  applicationId: number;
  slug: string;
  name: string;
  roadmapId: number;
  version: number;
  generatedOn: string;
  /** The verified deadline the dates count back from, or null */
  deadline: string | null;
  tasks: PlanTask[];
}

/** Tasks in plan order: dated tasks by date, tasks without a date last; the server's order breaks ties. */
export function toPlan(app: Pick<Application, "id" | "programme">, roadmap: Roadmap): Plan {
  const byId = new Map(roadmap.tasks.map((t) => [t.id, t]));
  const tasks: PlanTask[] = roadmap.tasks.map((t, index) => ({ t, index }))
    .sort((a, b) => (a.t.due_date ?? "9999").localeCompare(b.t.due_date ?? "9999") || a.index - b.index)
    .map(({ t }) => ({
      id: t.id,
      key: t.key ?? null,
      title: t.title,
      reason: t.reason,
      type: t.type,
      dueDate: t.due_date ?? null,
      asap: t.asap,
      done: t.done,
      kept: t.kept,
      dependsOn: t.depends_on,
      blockedBy: t.depends_on.filter((d) => byId.get(d) && !byId.get(d)!.done).map((d) => byId.get(d)!.title),
    }));
  const dated = roadmap.tasks.find((t) => t.due_date);
  const deadline = dated?.due_date ? shift(dated.due_date, dated.offset_days) : null;
  return {
    applicationId: app.id,
    slug: app.programme.slug,
    name: app.programme.name,
    roadmapId: roadmap.roadmap_id,
    version: roadmap.version,
    generatedOn: roadmap.generated_on,
    deadline,
    tasks,
  };
}

function shift(iso: string, days: number): string {
  const d = new Date(iso + "T00:00:00Z");
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

/** The applications that can have a plan; a withdrawn or finished one is left out. */
const ACTIVE: Application["status"][] = ["shortlisted", "preparing", "submitted"];

export async function fetchPlans(token: string, client: Client = api, signal?: AbortSignal): Promise<Plan[]> {
  const apps = await client.request("get", "/applications", { token, query: {}, signal });
  const open = apps.filter((a) => ACTIVE.includes(a.status));
  return Promise.all(
    open.map(async (a) => toPlan(a, await client.request("get", "/applications/{application_id}/roadmap", { token, path: { application_id: a.id }, signal })))
  );
}

export interface Recomputation {
  /** The version before and after */
  from: number;
  to: number;
  added: string[];
  removed: string[];
}

/** What a recomputation changed, by task key. Null when the plan stayed the same version. */
export function compare(before: Plan, after: Plan): Recomputation | null {
  if (after.version === before.version) return null;
  const title = (p: Plan) => new Map(p.tasks.filter((t) => t.key).map((t) => [t.key!, t.title]));
  const a = title(before);
  const b = title(after);
  return {
    from: before.version,
    to: after.version,
    added: [...b].filter(([k]) => !a.has(k)).map(([, v]) => v),
    removed: [...a].filter(([k]) => !b.has(k)).map(([, v]) => v),
  };
}

export interface Updated {
  plan: Plan;
  change: Recomputation | null;
}

/** Marks a task done or not done, then reads the plan again: a recomputation can give the tasks new ids. */
export async function setTaskDone(plan: Plan, taskId: number, done: boolean, token: string, client: Client = api, signal?: AbortSignal): Promise<Updated> {
  await client.request("patch", "/roadmap/tasks/{task_id}", { token, path: { task_id: taskId }, body: { done }, signal });
  const roadmap = await client.request("get", "/applications/{application_id}/roadmap", { token, path: { application_id: plan.applicationId }, signal });
  const next = toPlan({ id: plan.applicationId, programme: { slug: plan.slug, name: plan.name } as Application["programme"] }, roadmap);
  return { plan: next, change: compare(plan, next) };
}
