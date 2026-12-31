import type { CatalogueEntry } from "./catalogue-api";
import type { Program } from "./types";

export interface Institution {
  id: string;
  name: string;
  country: string;
  city: string | null;
  websiteUrl: string | null;
}

/** The universities that have at least one programme in the API, built from the programme list. */
export function institutionsOf(entries: CatalogueEntry[]): Institution[] {
  const seen = new Map<string, Institution>();
  for (const { university: u } of entries) {
    if (!seen.has(u.id)) seen.set(u.id, { id: u.id, name: u.name, country: u.country, city: u.city || null, websiteUrl: u.websiteUrl ?? null });
  }
  return Array.from(seen.values());
}

/** Programmes of this institution. */
export const programsOf = (entries: CatalogueEntry[], id: string): Program[] => entries.filter((e) => e.university.id === id).map((e) => e.program);

export function institutionCountries(institutions: Institution[]): string[] {
  return Array.from(new Set(institutions.map((i) => i.country))).sort((a, b) => a.localeCompare(b));
}

export const hostOf = (url: string | null) => (url ? url.replace(/^https?:\/\/(www\.)?/, "").split("/")[0] : null);
