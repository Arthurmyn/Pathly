import bolashak from "./data/bolashak-institutions.json";
import { programs, universities } from "./catalogue";
import type { Program } from "./types";

export interface Institution {
  id: string;
  name: string;
  nameRu: string | null;
  country: string;
  city: string | null;
  websiteUrl: string | null;
  /** "bolashak": from the Bolashak 2024-2026 list. "catalogue": a university with loaded programmes. */
  origin: "bolashak" | "catalogue";
  /** Row number in the Bolashak list. */
  listNo: number | null;
}

interface BolashakRow {
  id: string;
  no: number;
  name: string;
  nameRu: string;
  country: string;
  websiteUrl: string | null;
}

const listed: Institution[] = (bolashak as BolashakRow[]).map((b) => ({ id: b.id, name: b.name, nameRu: b.nameRu, country: b.country, city: null, websiteUrl: b.websiteUrl, origin: "bolashak", listNo: b.no }));
const listedIds = new Set(listed.map((i) => i.id));
// Universities of the loaded catalogue that are not on the Bolashak list (none until data is loaded).
const extra: Institution[] = universities
  .filter((u) => !listedIds.has(u.id))
  .map((u) => ({ id: u.id, name: u.name, nameRu: null, country: u.country, city: u.city, websiteUrl: null, origin: "catalogue", listNo: null }));

export const institutions: Institution[] = [...listed, ...extra];

export const getInstitution = (id: string) => institutions.find((i) => i.id === id);

/** Programmes of this institution that Pathly has data for. */
export const programsOf = (id: string): Program[] => programs.filter((p) => p.universityId === id);

export function institutionCountries(): string[] {
  return Array.from(new Set(institutions.map((i) => i.country))).sort((a, b) => a.localeCompare(b));
}

export const hostOf = (url: string | null) => (url ? url.replace(/^https?:\/\/(www\.)?/, "").split("/")[0] : null);
