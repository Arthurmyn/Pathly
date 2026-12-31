import type { I18n } from "@/lib/i18n/store";
import type { CatalogueEntry } from "@/lib/catalogue-api";
import type { Requirement } from "@/lib/types";
import type { RelatedItem, SourceItem } from "./rail";

/** Distinct sources behind the requirements shown on a page. */
export function sourcesFor(reqs: Requirement[], { m, f, date }: I18n): SourceItem[] {
  const seen = new Map<string, SourceItem>();
  for (const r of reqs) {
    if (!r.source || seen.has(r.source.url)) continue;
    const host = r.source.url.replace(/^https?:\/\//, "").split("/")[0];
    seen.set(r.source.url, {
      id: r.source.url,
      name: r.source.title,
      detail: `${host} · ${f(m.source.tier, { n: r.source.tier })} · ${r.verifiedAt ? date(r.verifiedAt) : m.source.notVerified}`,
      href: r.source.url,
    });
  }
  return Array.from(seen.values());
}

const SKIP = new Set(["of", "the", "and", "de", "la", "del", "for", "für", "von", "der", "du", "des"]);

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter((w) => w && !SKIP.has(w.toLowerCase()))
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join("");
}

/** Other programmes of the API's list: same level first, then the rest. */
export function relatedFor(slug: string, entries: CatalogueEntry[], { m }: I18n, limit = 2): RelatedItem[] {
  const current = entries.find((e) => e.program.slug === slug)?.program;
  return entries
    .filter((e) => e.program.slug !== slug)
    .sort((a, b) => Number(b.program.level === current?.level) - Number(a.program.level === current?.level))
    .slice(0, limit)
    .map(({ program: p, university: uni }) => ({ slug: p.slug, title: `${p.name}, ${uni.name}`, description: p.summary, meta: `${m.level[p.level]} · ${uni.country}`, initials: initials(uni.name) }));
}
