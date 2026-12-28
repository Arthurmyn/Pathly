import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { ApiError, createClient } from "@/lib/api/client";
import { fetchProgramme, fetchProgrammes, toProgramme, universityIdOf } from "@/lib/catalogue-api";
import type { components } from "@/lib/api/schema";

type Summary = components["schemas"]["app__schemas__programmes__ProgrammeSummary"];
type Detail = components["schemas"]["ProgrammeWithRequirements"];

const source = { url: "https://example.edu/page", title: "Official page", tier: 1 };
const deadline = { id: 5, kind: "application", label: "Application deadline", operator: "lte", due_date: "2027-02-15", pathway: "Standard", status: "verified", verified_at: "2026-12-20", valid_until: "2027-08-31", conflict_note: null, source } as const;

function summary(id: number, slug: string, level: Summary["level"], country: string): Summary {
  return {
    id, slug, name: `Programme ${id}`, level, field: "Computer Science", language: "English", format: "on_campus", official_url: `https://example.edu/${slug}`,
    university: { id: id * 10, name: `Harvard University (SEAS) ${id}`, country, website_url: "https://example.edu" },
    requirements_total: 6, requirements_verified: 2, application_deadline: id === 1 ? deadline : null,
  };
}

const detail: Detail = {
  ...summary(1, "p1", "master", "USA"),
  deadlines: [deadline],
  requirements: [
    { id: 11, kind: "language_min", label: "IELTS minimum", operator: "gte", value: 6.5, test: "ielts", section_min: 6, unit: null, pathway: "Standard", status: "verified", verified_at: "2026-12-20", valid_until: "2027-06-18", conflict_note: null, source },
    { id: 12, kind: "gpa_min", label: "Minimum GPA", operator: "gte", value: null, test: null, section_min: null, unit: "GPA, 4.0 scale", pathway: "Standard", status: "missing", verified_at: null, valid_until: null, conflict_note: null, source },
  ],
};

/** A stand-in for the API that records every URL it is asked for. */
function fakeApi(programmes: Summary[], pageSize = 200) {
  const urls: string[] = [];
  const fetchImpl = (async (input: RequestInfo | URL) => {
    const url = new URL(String(input));
    urls.push(url.pathname + url.search);
    const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
    if (url.pathname === "/programs") {
      const limit = Math.min(Number(url.searchParams.get("limit") ?? 50), pageSize);
      const offset = Number(url.searchParams.get("offset") ?? 0);
      const levels = url.searchParams.getAll("level");
      const hit = programmes.filter((p) => !levels.length || levels.includes(p.level));
      return json({ total: hit.length, limit, offset, items: hit.slice(offset, offset + limit) });
    }
    if (url.pathname === "/programs/1") return json(detail);
    return json({ code: "not_found", message: "Programme not found" }, 404);
  }) as typeof fetch;
  return { client: createClient({ baseUrl: "http://api.test", fetch: fetchImpl }), urls };
}

describe("catalogue from the API", () => {
  it("maps a programme with its requirements, status, source and verification dates", () => {
    const p = toProgramme(detail);
    expect(p.program).toMatchObject({ slug: "p1", level: "master", format: "On campus", officialUrl: "https://example.edu/p1" });
    expect(p.university).toMatchObject({ id: "harvard-university-seas-1", country: "USA" });
    const [ielts, gpa] = p.requirements;
    expect(ielts).toMatchObject({ id: "11", programSlug: "p1", kind: "language_min", test: "ielts", sectionMin: 6, value: 6.5, status: "verified", verifiedAt: "2026-12-20", validUntil: "2027-06-18" });
    expect(ielts.source).toEqual({ url: "https://example.edu/page", title: "Official page", tier: 1 });
    expect(gpa).toMatchObject({ value: null, status: "missing", unit: "GPA, 4.0 scale" });
    expect(p.program.deadline).toMatchObject({ date: "2027-02-15", status: "verified", verifiedAt: "2026-12-20", validUntil: "2027-08-31" });
    expect(universityIdOf("Harvard University (SEAS)")).toBe("harvard-university-seas");
  });

  it("shows a missing deadline when the programme has none", () => {
    expect(toProgramme({ ...detail, deadlines: [], application_deadline: null }).program.deadline).toMatchObject({ date: null, status: "missing", source: null });
  });

  it("asks the API for the filters it supports, one parameter per value", async () => {
    const { client, urls } = fakeApi([summary(1, "p1", "master", "USA"), summary(2, "p2", "phd", "UK")]);
    const found = await fetchProgrammes({ level: ["master", "phd"], country: ["USA", "UK"], field: ["Computer Science"] }, client);
    expect(found).toHaveLength(2);
    expect(urls[0]).toBe("/programs?level=master&level=phd&country=USA&country=UK&field=Computer+Science&limit=200&offset=0");
    expect(found[0].program.deadline.date).toBe("2027-02-15"); // the list carries the deadline
    expect(found[1].program.deadline.status).toBe("missing");
  });

  it("pages through the list until every programme is loaded", async () => {
    const all = Array.from({ length: 5 }, (_, i) => summary(i + 1, `p${i + 1}`, "bachelor", "USA"));
    const { client, urls } = fakeApi(all, 2);
    // the fake serves two per page although 200 are asked for
    expect((await fetchProgrammes({}, client)).map((e) => e.program.slug)).toEqual(["p1", "p2", "p3", "p4", "p5"]);
    expect(urls).toHaveLength(3);
  });

  it("finds a programme by slug and loads its requirements by id", async () => {
    const { client, urls } = fakeApi([summary(1, "p1", "master", "USA"), summary(2, "p2", "phd", "UK")]);
    const p = await fetchProgramme("p1", client);
    expect(p?.requirements).toHaveLength(2);
    expect(urls.at(-1)).toBe("/programs/1");
    expect(await fetchProgramme("nope", client)).toBeNull();
  });

  it("turns an API error into an ApiError with its code and message", async () => {
    const failing = createClient({ baseUrl: "http://api.test", fetch: (async () => new Response(JSON.stringify({ code: "internal_error", message: "Something went wrong" }), { status: 500 })) as typeof fetch });
    await expect(fetchProgrammes({}, failing)).rejects.toMatchObject({ status: 500, code: "internal_error" });
    const offline = createClient({ baseUrl: "http://api.test", fetch: (async () => { throw new TypeError("fetch failed"); }) as typeof fetch });
    await expect(fetchProgramme("p1", offline)).rejects.toBeInstanceOf(ApiError);
  });
});

describe("the programme pages read no data file", () => {
  const read = (file: string) => readFileSync(join(__dirname, "../../src/frontend", file), "utf8");
  it("do not import the static catalogue or the browser's copy of the requirements", () => {
    for (const file of ["components/catalogue.tsx", "components/program-view.tsx", "app/(public)/programs/[slug]/page.tsx"]) {
      const source = read(file);
      expect(source, file).not.toMatch(/catalogue\.json|data\//);
      expect(source, file).not.toMatch(/\b(getProgram|getUniversity|getRequirements|requirementsFor|programs, universities)\b/);
      expect(source, file).not.toMatch(/import \{[^}]*\b(programs|universities)\b[^}]*\} from "@\/lib\/catalogue"/);
    }
  });
});
