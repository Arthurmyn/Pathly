/**
 * The programme catalogue shown on the website: universities with programmes, their requirements
 * and deadlines. Only verified data supplied by the team goes into `data/catalogue.json`; nothing
 * here is invented. It holds the 20 pilot programmes (docs/pilot-programmes.md) with requirements stored as Missing until confirmed, and later it comes from the API.
 */
import data from "./data/catalogue.json";
import type { Program, Requirement, University } from "./types";

export const universities: University[] = data.universities as University[];
export const programs: Program[] = data.programs as Program[];
export const requirements: Requirement[] = data.requirements as Requirement[];

export const getProgram = (slug: string) => programs.find((p) => p.slug === slug);
export const getUniversity = (id: string) => universities.find((u) => u.id === id);
export const getRequirements = (slug: string) => requirements.filter((r) => r.programSlug === slug);
export const getRequirement = (id: string) => requirements.find((r) => r.id === id);

export const LEVEL_LABEL = { bachelor: "Bachelor's", master: "Master's", phd: "Doctoral / PhD" } as const;
