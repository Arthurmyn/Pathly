import { describe, expect, it } from "vitest";
import { programs, requirements, universities } from "@/lib/catalogue";
import pilot from "@/lib/data/pilot-programmes.json";
import template from "@/lib/data/programme-template.json";

describe("pilot programmes (DIP-53)", () => {
  it("lists 20 programmes across Bachelor, Master and PhD", () => {
    expect(programs).toHaveLength(20);
    expect(pilot).toHaveLength(20);
    expect(new Set(programs.map((p) => p.slug)).size).toBe(20);
    for (const level of ["bachelor", "master", "phd"] as const) {
      expect(programs.filter((p) => p.level === level).length, level).toBeGreaterThan(0);
    }
  });

  it("shows 20 institutions, each with a website", () => {
    expect(universities).toHaveLength(20);
    for (const u of universities) expect(u.websiteUrl, u.id).toMatch(/^https:\/\/[^/]+\.[^/]+$/);
    for (const p of programs) expect(p.officialUrl, p.slug).toMatch(/^https:\/\//);
  });

  it("holds one record for every item the template expects for the level", () => {
    const levels = template.levels as Record<string, { kind: string; label: string }[]>;
    for (const p of programs) {
      const expected = levels[p.level].map((t) => `${t.kind}|${t.label}`).sort();
      const stored = requirements.filter((r) => r.programSlug === p.slug).map((r) => `${r.kind}|${r.label}`).sort();
      expect(stored, p.slug).toEqual(expected);
    }
  });

  it("never marks a collected-but-unconfirmed value Verified", () => {
    // Every sheet row is "Partially verified" and no record carries a Tier 1 source yet.
    for (const r of requirements) {
      expect(["missing", "conflict"], r.id).toContain(r.status);
      expect(r.value, r.id).toBeNull();
      expect(r.source, r.id).toBeNull();
    }
    for (const p of programs) {
      expect(["missing", "conflict"], p.slug).toContain(p.deadline.status);
      expect(p.deadline.date, p.slug).toBeNull();
    }
  });

  it("keeps the conflicts of the sheet visible", () => {
    const berkeley = programs.find((p) => p.slug.startsWith("p04-"))!;
    expect(berkeley.deadline.status).toBe("conflict");
    expect(berkeley.deadline.conflictNote).toMatch(/7 Jan/);
    const imperial = requirements.filter((r) => r.programSlug.startsWith("p18-") && r.status === "conflict");
    expect(imperial.map((r) => r.test).sort()).toEqual(["ielts", "toefl"]);
  });
});
