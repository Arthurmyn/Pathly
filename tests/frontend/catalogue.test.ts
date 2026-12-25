import { describe, expect, it } from "vitest";
import { programs, requirements, universities } from "@/lib/catalogue";
import { institutions } from "@/lib/institutions";

// The website shows only data the team supplied from official sources; invented demo records live
// in tests/frontend/fixtures.ts and must never reach the catalogue.
const INVENTED = /\.example(\/|$)/;

describe("website catalogue", () => {
  it("has no invented universities or reserved .example sources", () => {
    const urls = [
      ...programs.flatMap((p) => [p.officialUrl, p.deadline.source?.url]),
      ...requirements.map((r) => r.source?.url),
    ].filter((u): u is string => !!u);
    expect(urls.filter((u) => INVENTED.test(new URL(u).hostname + "/"))).toEqual([]);
    expect(universities.map((u) => u.id)).not.toContain("steppe-tech");
  });

  it("links every programme to a university and every requirement to a programme", () => {
    const uni = new Set(universities.map((u) => u.id));
    const slugs = new Set(programs.map((p) => p.slug));
    for (const p of programs) expect(uni.has(p.universityId), p.slug).toBe(true);
    for (const r of requirements) expect(slugs.has(r.programSlug), r.id).toBe(true);
  });

  it("lists institutions only from the loaded catalogue", () => {
    const ids = new Set(universities.map((u) => u.id));
    for (const i of institutions) expect(ids.has(i.id), i.id).toBe(true);
  });
});
