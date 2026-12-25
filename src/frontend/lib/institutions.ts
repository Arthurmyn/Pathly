import pilot from "./data/pilot-programmes.json";
import { programs, universities } from "./catalogue";
import type { Program } from "./types";

export interface Institution {
  id: string;
  name: string;
  nameRu: string | null;
  country: string;
  city: string | null;
  websiteUrl: string | null;
  /** Row number of the university in the Bolashak 2024-2026 list of recommended universities. */
  listNo: number | null;
}

interface PilotRow {
  universityId: string;
  listNo: number;
}

const listNo = new Map((pilot as PilotRow[]).map((p) => [p.universityId, p.listNo]));

/** The universities of the pilot catalogue (DIP-53). */
export const institutions: Institution[] = universities.map((u) => ({
  id: u.id,
  name: u.name,
  nameRu: null,
  country: u.country,
  city: u.city || null,
  websiteUrl: u.websiteUrl ?? null,
  listNo: listNo.get(u.id) ?? null,
}));

export const getInstitution = (id: string) => institutions.find((i) => i.id === id);

/** Programmes of this institution that Pathly has data for. */
export const programsOf = (id: string): Program[] => programs.filter((p) => p.universityId === id);

export function institutionCountries(): string[] {
  return Array.from(new Set(institutions.map((i) => i.country))).sort((a, b) => a.localeCompare(b));
}

export const hostOf = (url: string | null) => (url ? url.replace(/^https?:\/\/(www\.)?/, "").split("/")[0] : null);
