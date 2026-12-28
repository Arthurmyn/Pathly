import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import catalogue from "@/lib/data/catalogue.json";
import type { Program, Requirement, University } from "@/lib/types";
import pilot from "@/lib/data/pilot-programmes.json";
import template from "@/lib/data/programme-template.json";

// The website no longer reads these files: it shows what the API returns. They are the collected pilot
// data that the import and seed scripts start from.
const programs = catalogue.programs as Program[];
const requirements = catalogue.requirements as Requirement[];
const universities = catalogue.universities as University[];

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

  it("gives every requirement and deadline a source, a tier and a status", () => {
    for (const r of requirements) {
      expect(r.source, r.id).not.toBeNull();
      expect(r.source!.tier, r.id).toBe(1);
      expect(r.source!.url, r.id).toMatch(/^https:\/\//);
      expect(r.source!.retrievedAt, r.id).toMatch(/^\d{4}-\d{2}-\d{2}$/);
      expect(["verified", "unverified", "stale", "missing", "conflict"], r.id).toContain(r.status);
    }
    for (const p of programs) {
      expect(p.deadline.source, p.slug).not.toBeNull();
      expect(p.deadline.source!.tier, p.slug).toBe(1);
      for (const f of p.facts ?? []) expect(f.source.tier, `${p.slug} ${f.key}`).toBe(1);
    }
  });

  it("stores a value only together with the sentence of the page that states it", () => {
    for (const r of requirements.filter((x) => x.value !== null)) {
      expect(r.quote, r.id).toBeTruthy();
      expect(r.status, r.id).not.toBe("missing");
    }
    for (const p of programs.filter((x) => x.deadline.date !== null)) expect(p.deadline.quote, p.slug).toBeTruthy();
  });

  it("marks a record Verified only after a second member reviewed it", () => {
    const records = [...requirements, ...programs.map((p) => p.deadline), ...programs.flatMap((p) => p.facts ?? [])];
    for (const r of records.filter((x) => x.status === "verified")) {
      expect(r.reviewedBy, "reviewer").toBeTruthy();
      expect(r.reviewedBy).not.toMatch(/^Claude/);
      expect(r.verifiedAt).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    }
  });

  it("archives the page of every record whose page could be fetched", () => {
    const root = join(__dirname, "../..");
    const manifest = JSON.parse(readFileSync(join(root, "docs/snapshots/manifest.json"), "utf8"));
    for (const p of programs) {
      const snap = p.deadline.source!.snapshot;
      if (snap) {
        expect(existsSync(join(root, snap)), p.slug).toBe(true);
        expect(Object.values(manifest).some((m) => (m as { file: string | null }).file === snap), p.slug).toBe(true);
      } else {
        expect(p.deadline.note, p.slug).toMatch(/could not be archived/);
      }
    }
  });

  it("keeps the conflicts of the sheet visible", () => {
    const berkeley = programs.find((p) => p.slug.startsWith("p04-"))!;
    // Berkeley's page is blocked for archiving, so the sheet's conflict is kept.
    expect(berkeley.deadline.status).toBe("conflict");
    expect(berkeley.deadline.conflictNote).toMatch(/7 Jan/);
    const imperial = requirements.filter((r) => r.programSlug.startsWith("p18-") && r.status === "conflict");
    expect(imperial.map((r) => r.test).sort()).toEqual(["ielts", "toefl"]);
  });
});
