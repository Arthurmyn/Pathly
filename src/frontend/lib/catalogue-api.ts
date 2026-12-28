/**
 * The programme catalogue from the API (DIP-60).
 *
 * `GET /programs` lists programmes (filters: level, country, field) and `GET /programs/{id}` gives one
 * with its requirements and deadlines, each with its status today, source (URL, title, tier) and
 * verification dates. This file turns those answers into the `Program`, `University` and `Requirement`
 * shapes the pages use, and loads them. Nothing here comes from a data file.
 *
 * The API has no slug lookup, so a page that knows only the slug finds the id in the list first.
 * Notes, quotes and fees (`Program.facts`) are not in the API yet, so they are not shown.
 */
import { createClient, type Client, type ResponseOf } from "./api/client";
import type { components } from "./api/schema";
import type { DataStatus, Deadline, DegreeLevel, Program, Requirement, University } from "./types";

type Summary = components["schemas"]["app__schemas__programmes__ProgrammeSummary"];
type Detail = components["schemas"]["ProgrammeWithRequirements"];
type RequirementView = components["schemas"]["RequirementView"];
type DeadlineView = components["schemas"]["DeadlineView"];

const FORMAT: Record<Summary["format"], Program["format"]> = { on_campus: "On campus", online: "Online", hybrid: "Hybrid" };

/** `Harvard University (SEAS)` gives `harvard-university-seas`: the id the institution pages use. */
export function universityIdOf(name: string): string {
  return name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
}

export interface CatalogueEntry {
  /** The API's id, needed to load the programme's requirements. */
  apiId: number;
  program: Program;
  university: University;
  /** Requirements that are Verified today according to the API. */
  verified: number;
  total: number;
}

export interface CatalogueProgramme extends CatalogueEntry {
  requirements: Requirement[];
}

function toUniversity(u: Summary["university"]): University {
  return { id: universityIdOf(u.name), name: u.name, country: u.country, city: "", websiteUrl: u.website_url ?? undefined };
}

const source = (s: RequirementView["source"]) => ({ url: s.url, title: s.title, tier: (s.tier === 1 || s.tier === 2 ? s.tier : 3) as 1 | 2 | 3 });

function toDeadline(d: DeadlineView | undefined): Deadline {
  if (!d) {
    return { label: "Application deadline", date: null, source: null, status: "missing", verifiedAt: null, validUntil: null };
  }
  return {
    label: d.label,
    date: d.due_date ?? null,
    source: source(d.source),
    status: d.status as DataStatus,
    verifiedAt: d.verified_at ?? null,
    validUntil: d.valid_until ?? null,
    ...(d.conflict_note ? { conflictNote: d.conflict_note } : {}),
  };
}

export function toRequirement(r: RequirementView, programSlug: string): Requirement {
  return {
    id: String(r.id),
    programSlug,
    kind: r.kind as Requirement["kind"],
    label: r.label,
    value: (r.value ?? null) as Requirement["value"],
    ...(r.test ? { test: r.test } : {}),
    ...(r.section_min != null ? { sectionMin: r.section_min } : {}),
    ...(r.unit ? { unit: r.unit } : {}),
    pathway: r.pathway,
    source: source(r.source),
    status: r.status as DataStatus,
    verifiedAt: r.verified_at ?? null,
    validUntil: r.valid_until ?? null,
    ...(r.conflict_note ? { conflictNote: r.conflict_note } : {}),
  };
}

export function toEntry(s: Summary, deadline?: DeadlineView): CatalogueEntry {
  const level: DegreeLevel = s.level;
  return {
    apiId: s.id,
    university: toUniversity(s.university),
    verified: s.requirements_verified,
    total: s.requirements_total,
    program: {
      slug: s.slug,
      name: s.name,
      universityId: universityIdOf(s.university.name),
      level,
      field: s.field,
      language: s.language,
      format: FORMAT[s.format],
      officialUrl: s.official_url,
      summary: "",
      deadline: toDeadline(deadline ?? s.application_deadline ?? undefined),
    },
  };
}

export function toProgramme(d: Detail): CatalogueProgramme {
  const deadline = d.deadlines.find((x) => x.kind === "application") ?? d.deadlines[0];
  return { ...toEntry(d, deadline), requirements: d.requirements.map((r) => toRequirement(r, d.slug)) };
}

export interface ServerFilters {
  level?: DegreeLevel[];
  country?: string[];
  field?: string[];
}

const PAGE = 200; // the API's largest page

/**
 * Every programme that matches the filters, each with its application deadline. The list is paged until
 * `total` is reached.
 */
export async function fetchProgrammes(filters: ServerFilters = {}, client: Client = createClient(), signal?: AbortSignal): Promise<CatalogueEntry[]> {
  const out: CatalogueEntry[] = [];
  for (let offset = 0; ; offset = out.length) {
    const page: ResponseOf<"/programs", "get"> = await client.request("get", "/programs", {
      query: { level: filters.level?.length ? filters.level : undefined, country: filters.country?.length ? filters.country : undefined, field: filters.field?.length ? filters.field : undefined, limit: PAGE, offset },
      signal,
    });
    out.push(...page.items.map((s) => toEntry(s)));
    if (out.length >= page.total || page.items.length === 0) return out;
  }
}

/** One programme with its requirements and deadline, found by slug; null when no programme has it. */
export async function fetchProgramme(slug: string, client: Client = createClient(), signal?: AbortSignal): Promise<CatalogueProgramme | null> {
  const entry = (await fetchProgrammes({}, client, signal)).find((e) => e.program.slug === slug);
  if (!entry) return null;
  const detail = await client.request("get", "/programs/{programme_id}", { path: { programme_id: entry.apiId }, signal });
  return toProgramme(detail);
}
