import type { CatalogueEntry } from "./catalogue-api";

/** Countries of the universities the API lists, sorted by name: the only countries a programme can be in. */
export function countriesOf(entries: CatalogueEntry[]): string[] {
  return Array.from(new Set(entries.map((e) => e.university.country))).sort((a, b) => a.localeCompare(b));
}
