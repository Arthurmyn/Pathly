import { describe, expect, it } from "vitest";
import { programs, universities } from "@/lib/catalogue";
import { institutions, programsOf } from "@/lib/institutions";

describe("institutions", () => {
  it("are the universities of the pilot catalogue, each once", () => {
    expect(institutions).toHaveLength(universities.length);
    expect(new Set(institutions.map((i) => i.id)).size).toBe(institutions.length);
  });

  it("has no duplicate (name, country) pair", () => {
    const keys = institutions.map((i) => `${i.name.toLowerCase()}|${i.country}`);
    expect(new Set(keys).size).toBe(keys.length);
  });

  it("gives every institution at least one pilot programme", () => {
    for (const i of institutions) expect(programsOf(i.id).length, i.id).toBeGreaterThan(0);
    expect(institutions.flatMap((i) => programsOf(i.id))).toHaveLength(programs.length);
  });
});
