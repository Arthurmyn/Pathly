import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { ApiError, createClient } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { ReportBody } from "@/components/eligibility-report";
import { fetchReport, findApplicationId, shortlist, summarySentence, toReportView } from "@/lib/eligibility-api";

type Report = components["schemas"]["EligibilityReport"];
type Result = components["schemas"]["RequirementResult"];

const source = { url: "https://example.edu/admissions", title: "Admissions page", tier: 1 };

function result(id: number, outcome: Result["outcome"], extra: Partial<Result> = {}): Result {
  return {
    requirement_id: id, kind: "gpa_min", label: `Requirement ${id}`, pathway: "Standard", outcome,
    rule: "Your GPA must be at least 3.0.", applicant_value: "3.4 / 4.0", profile_has_value: true,
    explanation: "Your value meets the rule.", source,
    verification: { status: "verified", verified_at: "2026-12-01", valid_until: "2027-06-01", text: "Verified on 1 Dec 2026" },
    gap_reason: null, ...extra,
  };
}

const report: Report = {
  application_id: 7, programme: { id: 3, slug: "p3", name: "MSc Data Science" }, evaluated_on: "2026-12-28", profile_saved: true,
  summary: { total: 4, met: 1, not_met: 1, pending: 0, unknown: 2, all_met: false, gaps: [] },
  results: [
    result(1, "met"),
    result(2, "not_met", { gap_reason: "requirement_not_met", applicant_value: "2.5 / 4.0", explanation: "Your GPA is below the minimum." }),
    result(3, "unknown", { gap_reason: "record_unverified", verification: { status: "unverified", verified_at: null, valid_until: null, text: "Not verified yet" } }),
    result(4, "unknown", { gap_reason: "profile_value_missing", applicant_value: "not in your profile" }),
  ],
};

function fakeApi(opts: { applications?: unknown[]; created?: unknown } = {}) {
  const calls: { method: string; path: string; auth: string | null }[] = [];
  const fetchImpl = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input));
    const headers = init?.headers as Record<string, string>;
    calls.push({ method: init?.method ?? "GET", path: url.pathname, auth: headers.Authorization ?? null });
    const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
    if (url.pathname === "/applications" && init?.method === "GET") return json(opts.applications ?? []);
    if (url.pathname === "/applications" && init?.method === "POST") return json(opts.created ?? { id: 9 }, 201);
    if (url.pathname === "/applications/7/eligibility") return json(report);
    if (url.pathname === "/applications/8/eligibility") return json({ code: "not_found", message: "Application not found", request_id: "r", detail: null }, 404);
    return json({ code: "not_found", message: "no", request_id: "r", detail: null }, 404);
  }) as typeof fetch;
  return { client: createClient({ baseUrl: "http://api.test", fetch: fetchImpl }), calls };
}

describe("eligibility report mapping", () => {
  const view = toReportView(report);

  it("takes the counts from the summary", () => {
    expect(view.counts).toEqual({ total: 4, met: 1, not_met: 1, pending: 0, unknown: 2 });
    expect(summarySentence(view.counts)).toBe("1 of 4 met, 1 not met, 2 unknown.");
    expect(summarySentence({ total: 2, met: 2, not_met: 0, pending: 0, unknown: 0 })).toBe("All 2 requirements are met.");
    expect(summarySentence({ total: 0, met: 0, not_met: 0, pending: 0, unknown: 0 })).toMatch(/No requirements/);
  });

  it("keeps rule, applicant value, source and verification date of every row", () => {
    expect(view.rows[0]).toMatchObject({ rule: "Your GPA must be at least 3.0.", applicantValue: "3.4 / 4.0", source, verifiedAt: "2026-12-01" });
  });

  it("gives a reason only for Unknown rows", () => {
    expect(view.rows.map((r) => r.unknownReason === null)).toEqual([true, true, false, false]);
    expect(view.rows[2].unknownReason).toMatch(/not verified/);
    expect(view.rows[3].unknownReason).toMatch(/no value/i);
  });

  it("has a text for every reason the API can send", () => {
    const reasons = ["requirement_not_met", "planned_not_taken", "profile_value_missing", "cannot_compare", "record_conflict", "record_stale", "record_unverified", "record_missing"] as const;
    for (const gap_reason of reasons) {
      const row = toReportView({ ...report, results: [result(1, "unknown", { gap_reason })] }).rows[0];
      expect(row.unknownReason).toBeTruthy();
    }
  });
});

describe("eligibility report loading", () => {
  it("finds the application of the programme and sends the token", async () => {
    const { client, calls } = fakeApi({ applications: [{ id: 5, programme: { slug: "other" } }, { id: 7, programme: { slug: "p3" } }] });
    expect(await findApplicationId("p3", "tok", client)).toBe(7);
    expect(await findApplicationId("missing", "tok", client)).toBeNull();
    expect(calls[0].auth).toBe("Bearer tok");
  });

  it("reads the report of the application", async () => {
    const { client, calls } = fakeApi();
    const view = await fetchReport(7, "tok", client);
    expect(view.programmeName).toBe("MSc Data Science");
    expect(calls[0]).toEqual({ method: "GET", path: "/applications/7/eligibility", auth: "Bearer tok" });
  });

  it("passes an API error on", async () => {
    const { client } = fakeApi();
    await expect(fetchReport(8, "tok", client)).rejects.toBeInstanceOf(ApiError);
  });

  it("shortlists a programme by the id the catalogue gives it", async () => {
    const calls: string[] = [];
    const fetchImpl = (async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = new URL(String(input));
      calls.push(`${init?.method} ${url.pathname}`);
      const json = (b: unknown, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { "Content-Type": "application/json" } });
      if (url.pathname === "/programs") return json({ items: [], total: 0 });
      return json({ id: 9 }, 201);
    }) as typeof fetch;
    await expect(shortlist("p3", "tok", createClient({ baseUrl: "http://api.test", fetch: fetchImpl }))).rejects.toThrow(/not in the catalogue/);
    expect(calls).toEqual(["GET /programs"]);
  });
});

describe("eligibility report view", () => {
  const html = renderToStaticMarkup(createElement(ReportBody, { view: toReportView(report) }));

  it("shows the four counts", () => {
    for (const o of ["met", "not_met", "pending", "unknown"]) expect(html).toContain(`data-count="${o}"`);
    expect(html).toContain("Met");
    expect(html).toContain("Not met");
  });

  it("shows outcome, rule, applicant value, source and date per requirement", () => {
    expect(html).toContain('data-requirement="2"');
    expect(html).toContain("2.5 / 4.0");
    expect(html).toContain("Your GPA must be at least 3.0.");
    expect(html).toContain("example.edu");
    expect(html).toContain("Verified 1 Dec 2026");
  });

  it("explains every Unknown and nothing else", () => {
    expect(html.match(/data-unknown-reason/g)).toHaveLength(2);
    expect(html).toContain("Why Unknown:");
  });

  it("asks for the profile when none is saved", () => {
    const empty = renderToStaticMarkup(createElement(ReportBody, { view: { ...toReportView(report), profileSaved: false } }));
    expect(empty).toContain("Your profile is empty");
  });
});
