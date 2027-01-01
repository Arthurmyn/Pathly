import { describe, expect, it } from "vitest";
import { ApiError, createClient } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { compare, fetchPlans, setTaskDone, toPlan } from "@/lib/roadmap-api";

type Task = components["schemas"]["TaskOut"];
type Roadmap = components["schemas"]["RoadmapOut"];

const programme = { id: 3, slug: "msc-ds", name: "MSc Data Science", level: "master", country: "UK", university: "Example University", official_url: "https://example.edu" } as const;
const app = { id: 7, status: "shortlisted", programme, created_at: "2026-12-01T00:00:00Z", status_changed_at: "2026-12-01T00:00:00Z", next_statuses: [] } as const;

function task(id: number, key: string, over: Partial<Task> = {}): Task {
  return { id, key, title: `Task ${key}`, reason: `Because of ${key}`, type: "action", offset_days: 30, due_date: "2027-01-15", date_status: "dated", asap: false, done: false, kept: false, gap_requirement_id: null, depends_on: [], ...over };
}

/** Version 1: a language test, then the documents (waits for it), then the submission. */
const v1: Roadmap = {
  application_id: 7, roadmap_id: 100, version: 1, generated_on: "2026-12-28", deadline_id: 5, deadline_date: "2027-02-14", total: 3, done: 0,
  tasks: [
    task(1, "language", { offset_days: 48, due_date: "2026-12-28", asap: true, title: "Take IELTS", reason: "Your IELTS is below the programme minimum" }),
    task(2, "documents", { offset_days: 20, due_date: "2027-01-25", depends_on: [1], title: "Prepare documents" }),
    task(3, "submit", { offset_days: 0, due_date: "2027-02-14", type: "submit", depends_on: [2], title: "Submit officially" }),
  ],
};

/** A stand-in for the API that keeps the roadmap and recomputes it when a task is ticked (scenario S2). */
function fakeApi() {
  let roadmap = v1;
  const calls: string[] = [];
  const fetchImpl = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input));
    calls.push(`${init?.method} ${url.pathname}`);
    const json = (b: unknown, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { "Content-Type": "application/json" } });
    if (url.pathname === "/applications") return json([app]);
    if (url.pathname === "/applications/7/roadmap") return json(roadmap);
    const m = url.pathname.match(/^\/roadmap\/tasks\/(\d+)$/);
    if (m && init?.method === "PATCH") {
      const id = Number(m[1]);
      if (!roadmap.tasks.some((t) => t.id === id)) return json({ code: "conflict", message: "The roadmap has a newer version; read it again", request_id: "r", detail: null }, 409);
      const done = JSON.parse(String(init.body)).done as boolean;
      // Ticking the language task changes the plan: new version, new ids, the finished task stays done.
      roadmap = {
        ...roadmap, roadmap_id: 101, version: 2, done: done ? 1 : 0,
        tasks: [
          task(11, "language", { offset_days: 48, due_date: "2026-12-28", title: "Take IELTS", done }),
          task(12, "documents", { offset_days: 20, due_date: "2027-01-25", depends_on: [11], title: "Prepare documents" }),
          task(13, "visa", { offset_days: 10, due_date: "2027-02-04", depends_on: [12], title: "Check visa rules" }),
          task(14, "submit", { offset_days: 0, due_date: "2027-02-14", type: "submit", depends_on: [13], title: "Submit officially" }),
        ],
      };
      return json({ task: roadmap.tasks[0], roadmap_id: 101, version: 2 });
    }
    return json({ code: "not_found", message: "no", request_id: "r", detail: null }, 404);
  }) as typeof fetch;
  return { client: createClient({ baseUrl: "http://api.test", fetch: fetchImpl }), calls };
}

describe("roadmap plan", () => {
  const plan = toPlan(app, v1);

  it("keeps the order, reasons and dates of the tasks", () => {
    expect(plan.tasks.map((t) => t.title)).toEqual(["Take IELTS", "Prepare documents", "Submit officially"]);
    expect(plan.tasks[0]).toMatchObject({ reason: "Your IELTS is below the programme minimum", dueDate: "2026-12-28", asap: true });
  });

  it("names what a task waits for until it is done", () => {
    expect(plan.tasks[1].blockedBy).toEqual(["Take IELTS"]);
    expect(plan.tasks[0].blockedBy).toEqual([]);
    const ticked = toPlan(app, { ...v1, tasks: v1.tasks.map((t) => (t.id === 1 ? { ...t, done: true } : t)) });
    expect(ticked.tasks[1].blockedBy).toEqual([]);
  });

  it("shows the stored deadline when the first task is moved to today", () => {
    // Planned 120 days before the deadline, so "due date plus offset" would be a date in April.
    const late = toPlan(app, { ...v1, tasks: [task(1, "language", { offset_days: 120, due_date: "2026-12-28", asap: true }), ...v1.tasks.slice(1)] });
    expect(late.deadline).toBe("2027-02-14");
  });

  it("counts back to the deadline and invents no date without one", () => {
    expect(plan.deadline).toBe("2027-02-14");
    const undated = toPlan(app, { ...v1, deadline_id: null, deadline_date: null, tasks: v1.tasks.map((t) => ({ ...t, due_date: null, date_status: "to_verify" as const })) });
    expect(undated.deadline).toBeNull();
    expect(undated.tasks.every((t) => t.dueDate === null)).toBe(true);
  });

  it("puts tasks without a date last", () => {
    const mixed = toPlan(app, { ...v1, tasks: [task(1, "a", { due_date: null, date_status: "to_verify" }), task(2, "b", { due_date: "2027-01-01" })] });
    expect(mixed.tasks.map((t) => t.key)).toEqual(["b", "a"]);
  });
});

describe("scenario S2: tick a task, the roadmap is recomputed", () => {
  it("loads the plan of every open application with the token", async () => {
    const { client } = fakeApi();
    const plans = await fetchPlans("tok", client);
    expect(plans).toHaveLength(1);
    expect(plans[0]).toMatchObject({ applicationId: 7, slug: "msc-ds", version: 1 });
  });

  it("leaves out applications that are no longer open", async () => {
    const fetchImpl = (async () => new Response(JSON.stringify([{ ...app, status: "withdrawn" }]), { status: 200 })) as typeof fetch;
    expect(await fetchPlans("tok", createClient({ baseUrl: "http://api.test", fetch: fetchImpl }))).toEqual([]);
  });

  it("marks the task done, reads the new version and reports what changed", async () => {
    const { client, calls } = fakeApi();
    const [plan] = await fetchPlans("tok", client);
    const { plan: next, change } = await setTaskDone(plan, 1, true, "tok", client);
    expect(calls.slice(-2)).toEqual(["PATCH /roadmap/tasks/1", "GET /applications/7/roadmap"]);
    expect(next.version).toBe(2);
    expect(next.tasks.find((t) => t.key === "language")).toMatchObject({ id: 11, done: true });
    expect(next.tasks.find((t) => t.key === "documents")!.blockedBy).toEqual([]);
    expect(change).toEqual({ from: 1, to: 2, added: ["Check visa rules"], removed: [] });
  });

  it("reports nothing when the version stays", () => {
    const plan = toPlan(app, v1);
    expect(compare(plan, plan)).toBeNull();
  });

  it("lists tasks the new plan no longer asks for", () => {
    const before = toPlan(app, v1);
    const after = toPlan(app, { ...v1, version: 2, tasks: v1.tasks.filter((t) => t.key !== "documents") });
    expect(compare(before, after)?.removed).toEqual(["Prepare documents"]);
  });

  it("passes on a 409 for a task of an older version", async () => {
    const { client } = fakeApi();
    const [plan] = await fetchPlans("tok", client);
    await expect(setTaskDone(plan, 99, true, "tok", client)).rejects.toMatchObject({ status: 409 });
    await expect(setTaskDone(plan, 99, true, "tok", client)).rejects.toBeInstanceOf(ApiError);
  });
});
