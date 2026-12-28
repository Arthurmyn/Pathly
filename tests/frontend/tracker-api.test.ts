import { describe, expect, it } from "vitest";
import { createClient } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { changeStatus, getChecklist, getReminderSettings, groupApplications, listApplications, removeApplication, saveReminderSettings, tickItem, withTick, type Application } from "@/lib/tracker-api";

type Item = components["schemas"]["ChecklistItemOut"];

function app(id: number, slug: string, status: Application["status"], next: Application["next_statuses"] = []): Application {
  return { id, status, next_statuses: next, created_at: "2026-12-01T00:00:00Z", status_changed_at: "2026-12-01T00:00:00Z", programme: { id, slug, name: `Programme ${slug}`, level: "master", university: "Example University", country: "UK", official_url: "https://example.edu" } };
}
const item = (key: string, done = false): Item => ({ key, kind: "requirement", label: key, detail: "rule", to_verify: false, done });

/** A server that keeps its state, so a second client (a reload) sees what the first one saved. */
function server() {
  const state = {
    apps: [app(1, "a", "shortlisted", ["preparing", "withdrawn"]), app(2, "b", "submitted", ["accepted", "rejected", "withdrawn"])],
    ticks: new Set<string>(),
    reminders: null as { email_enabled: boolean; offsets_days: number[] } | null,
  };
  const calls: string[] = [];
  const fetchImpl = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input));
    const method = init?.method ?? "GET";
    calls.push(`${method} ${url.pathname} ${(init?.headers as Record<string, string>).Authorization}`);
    const json = (b: unknown, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { "Content-Type": "application/json" } });
    const body = init?.body ? JSON.parse(String(init.body)) : null;
    if (url.pathname === "/applications") return json(state.apps);
    const one = url.pathname.match(/^\/applications\/(\d+)$/);
    if (one && method === "PATCH") {
      const cur = state.apps.find((a) => a.id === Number(one[1]))!;
      if (!cur.next_statuses.includes(body.status)) return json({ code: "conflict", message: `Cannot go from ${cur.status} to ${body.status}`, request_id: "r", detail: null }, 409);
      const next = app(cur.id, cur.programme.slug, body.status, body.status === "preparing" ? ["submitted", "withdrawn"] : []);
      state.apps = state.apps.map((a) => (a.id === cur.id ? next : a));
      return json(next);
    }
    if (one && method === "DELETE") {
      state.apps = state.apps.filter((a) => a.id !== Number(one[1]));
      return new Response(null, { status: 204 });
    }
    const list = url.pathname.match(/^\/applications\/1\/checklist(?:\/(.+))?$/);
    if (list && method === "GET") {
      const items = ["req-1", "doc-cv"].map((k) => item(k, state.ticks.has(k)));
      return json({ application_id: 1, programme_id: 1, total: 2, done: items.filter((i) => i.done).length, items });
    }
    if (list && method === "PUT") {
      if (body.done) state.ticks.add(list[1]!);
      else state.ticks.delete(list[1]!);
      return json(item(list[1]!, body.done));
    }
    if (url.pathname === "/reminder-settings" && method === "GET") return json({ ...(state.reminders ?? { email_enabled: true, offsets_days: [7, 3, 1] }), saved: state.reminders !== null });
    if (url.pathname === "/reminder-settings" && method === "PUT") {
      state.reminders = { email_enabled: body.email_enabled, offsets_days: [...body.offsets_days].sort((a: number, b: number) => b - a) };
      return json({ ...state.reminders, saved: true });
    }
    return json({ code: "not_found", message: "no", request_id: "r", detail: null }, 404);
  }) as typeof fetch;
  const client = () => createClient({ baseUrl: "http://api.test", fetch: fetchImpl });
  return { state, calls, client };
}

describe("application tracker", () => {
  it("shows the shortlist from the API with the signed-in token", async () => {
    const s = server();
    const apps = await listApplications("tok", s.client());
    expect(apps.map((a) => a.programme.slug)).toEqual(["a", "b"]);
    expect(s.calls[0]).toBe("GET /applications Bearer tok");
  });

  it("keeps a status change after a reload", async () => {
    const s = server();
    const changed = await changeStatus(1, "preparing", "tok", s.client());
    expect(changed.status).toBe("preparing");
    const reloaded = await listApplications("tok", s.client()); // a new client: nothing is kept in the browser
    expect(reloaded.find((a) => a.id === 1)?.status).toBe("preparing");
    expect(reloaded.find((a) => a.id === 1)?.next_statuses).toEqual(["submitted", "withdrawn"]);
  });

  it("refuses a step the API does not allow", async () => {
    const s = server();
    await expect(changeStatus(1, "enrolled", "tok", s.client())).rejects.toMatchObject({ status: 409 });
    expect((await listApplications("tok", s.client()))[0].status).toBe("shortlisted");
  });

  it("removes a programme from the shortlist for good", async () => {
    const s = server();
    await removeApplication(1, "tok", s.client());
    expect((await listApplications("tok", s.client())).map((a) => a.id)).toEqual([2]);
  });

  it("puts open applications first, the most advanced first, then the finished ones", () => {
    const { open, closed } = groupApplications([app(1, "a", "shortlisted"), app(2, "b", "withdrawn"), app(3, "c", "submitted"), app(4, "d", "preparing")]);
    expect(open.map((a) => a.status)).toEqual(["submitted", "preparing", "shortlisted"]);
    expect(closed.map((a) => a.status)).toEqual(["withdrawn"]);
  });
});

describe("checklist", () => {
  it("keeps a tick after a reload", async () => {
    const s = server();
    const ticked = await tickItem(1, "doc-cv", true, "tok", s.client());
    expect(ticked.done).toBe(true);
    const list = await getChecklist(1, "tok", s.client());
    expect(list.done).toBe(1);
    expect(list.items.find((i) => i.key === "doc-cv")?.done).toBe(true);
    await tickItem(1, "doc-cv", false, "tok", s.client());
    expect((await getChecklist(1, "tok", s.client())).done).toBe(0);
  });

  it("updates the count when one item changes", async () => {
    const s = server();
    const list = await getChecklist(1, "tok", s.client());
    expect(withTick(list, item("req-1", true)).done).toBe(1);
    expect(list.done).toBe(0);
  });
});

describe("reminder settings", () => {
  it("starts with the defaults and keeps what is saved after a reload", async () => {
    const s = server();
    expect(await getReminderSettings("tok", s.client())).toMatchObject({ saved: false, email_enabled: true, offsets_days: [7, 3, 1] });
    await saveReminderSettings({ email_enabled: false, offsets_days: [1, 30] }, "tok", s.client());
    expect(await getReminderSettings("tok", s.client())).toMatchObject({ saved: true, email_enabled: false, offsets_days: [30, 1] });
  });
});
