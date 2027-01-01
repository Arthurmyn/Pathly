import { describe, expect, it } from "vitest";
import { createClient } from "@/lib/api/client";
import { loadWorkspace } from "@/lib/workspace";

const programme = { id: 3, slug: "msc-ds", name: "MSc Data Science", level: "master", country: "UK", university: "Example University", official_url: "https://example.edu" };
const app = (id: number, status: string) => ({ id, status, programme: { ...programme, slug: `p${id}` }, created_at: "2026-12-01T00:00:00Z", status_changed_at: "2026-12-01T00:00:00Z", next_statuses: [] });
const roadmap = (id: number) => ({ application_id: id, roadmap_id: id, version: 1, generated_on: "2026-12-28", deadline_id: null, deadline_date: null, total: 0, done: 0, tasks: [] });
const report = (id: number) => ({ application_id: id, programme, evaluated_on: "2026-12-28", profile_saved: true, summary: { total: 0, met: 0, not_met: 0, pending: 0, unknown: 0 }, results: [] });

/** Answers only when `release` is called, so a test sees which requests are under way together. */
function heldApi() {
  const waiting: { path: string; release: () => void }[] = [];
  const calls: string[] = [];
  const fetchImpl = ((input: RequestInfo | URL) => {
    const path = new URL(String(input)).pathname;
    const id = Number(path.split("/")[2]);
    const body = path === "/applications" ? [app(7, "shortlisted"), app(8, "withdrawn")] : path.endsWith("/roadmap") ? roadmap(id) : report(id);
    calls.push(path);
    return new Promise<Response>((resolve) => waiting.push({ path, release: () => resolve(new Response(JSON.stringify(body), { status: 200 })) }));
  }) as typeof fetch;
  const step = async () => {
    await new Promise((r) => setTimeout(r));
    const now = waiting.splice(0);
    now.forEach((w) => w.release());
    return now.map((w) => w.path).sort();
  };
  return { client: createClient({ baseUrl: "http://api.test", fetch: fetchImpl }), calls, step };
}

describe("the applicant's workspace", () => {
  it("asks for the list once, then for the plans and the reports together", async () => {
    const { client, calls, step } = heldApi();
    const loading = loadWorkspace("tok", client);
    expect(await step()).toEqual(["/applications"]);
    expect(await step()).toEqual(["/applications/7/eligibility", "/applications/7/roadmap", "/applications/8/eligibility"]);
    const cards = await loading;
    expect(calls).toHaveLength(4);
    expect(cards.map((c) => [c.slug, c.report.applicationId, c.plan?.applicationId])).toEqual([["p7", 7, 7], ["p8", 8, undefined]]);
  });
});
