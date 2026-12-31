import { describe, expect, it } from "vitest";
import type { CatalogueEntry } from "@/lib/catalogue-api";
import { institutionCountries, institutionsOf, programsOf } from "@/lib/institutions";
import { countriesOf } from "@/lib/countries";
import { programs, universities } from "./fixtures";

// Entries as the API's programme list gives them, built from the invented test records.
const entries: CatalogueEntry[] = programs.map((program, n) => ({
  apiId: n + 1,
  program,
  university: universities.find((u) => u.id === program.universityId)!,
  verified: 0,
  total: 0,
}));

describe("institutions", () => {
  it("are the universities of the API's programmes, each once", () => {
    const list = institutionsOf(entries);
    expect(list).toHaveLength(new Set(programs.map((p) => p.universityId)).size);
    expect(new Set(list.map((i) => i.id)).size).toBe(list.length);
  });

  it("gives every institution at least one programme, and every programme to one institution", () => {
    const list = institutionsOf(entries);
    for (const i of list) expect(programsOf(entries, i.id).length, i.id).toBeGreaterThan(0);
    expect(list.flatMap((i) => programsOf(entries, i.id))).toHaveLength(programs.length);
  });

  it("lists no institution and no country while the API returns no programme", () => {
    expect(institutionsOf([])).toEqual([]);
    expect(countriesOf([])).toEqual([]);
  });

  it("lists the countries of the universities, sorted, each once", () => {
    const countries = institutionCountries(institutionsOf(entries));
    expect(countries).toEqual([...countries].sort((a, b) => a.localeCompare(b)));
    expect(countries).toEqual(countriesOf(entries));
    expect(new Set(countries).size).toBe(countries.length);
  });
});
