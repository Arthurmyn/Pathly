"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { useI18n } from "@/lib/i18n/store";
import { institutionsOf, institutionCountries, programsOf, type Institution } from "@/lib/institutions";
import { useAllProgrammes } from "@/lib/use-catalogue";
import type { CatalogueEntry } from "@/lib/catalogue-api";
import { FilterGroup, Option } from "./filter-ui";
import { IconChevron, IconFilter, IconSearch } from "./icons";
import { initials } from "./rail-data";
import { Button, EmptyState, Tag } from "./ui";

const PAGE_SIZE = 30;
const TILES = [
  { bg: "var(--deco-cyan)", fg: "var(--deco-teal)" },
  { bg: "var(--deco-sky)", fg: "var(--deco-navy)" },
  { bg: "var(--deco-sand)", fg: "var(--deco-navy)" },
  { bg: "var(--deco-aqua)", fg: "var(--deco-navy)" },
];

/** Initials on a decorative tile stand in for a logo: Pathly has no logos or photos of universities. */
export function InstitutionTile({ name, size = 56 }: { name: string; size?: number }) {
  const t = TILES[(name.charCodeAt(0) + name.length) % TILES.length];
  return (
    <span className="flex shrink-0 items-center justify-center rounded-2xl font-semibold" style={{ width: size, height: size, background: t.bg, color: t.fg, fontSize: size / 3 }} aria-hidden="true">
      {initials(name)}
    </span>
  );
}

function InstitutionRow({ i, entries }: { i: Institution; entries: CatalogueEntry[] }) {
  const { m } = useI18n();
  const progs = programsOf(entries, i.id);
  const byLevel = (["bachelor", "master", "phd"] as const).map((l) => [l, progs.filter((p) => p.level === l).length] as const).filter(([, c]) => c > 0);
  return (
    <li>
      <Link href={`/institutions/${i.id}`} className="lift flex flex-wrap items-center gap-x-4 gap-y-3 rounded-[20px] border border-line bg-surface p-4 shadow-[var(--shadow)] hover:border-primary">
        <InstitutionTile name={i.name} size={48} />
        <div className="min-w-0 flex-1 basis-56">
          <h2 className="text-lg font-semibold leading-snug">{i.name}</h2>
          <p className="text-sm text-muted">{i.city ? `${i.city}, ` : ""}{i.country}</p>
        </div>
        <div className="flex items-center gap-3 text-sm">
          {byLevel.map(([l, c]) => <Tag key={l}>{`${c} ${m.level[l]}`}</Tag>)}
          <span className="text-muted"><IconChevron size={16} /></span>
        </div>
      </Link>
    </li>
  );
}

export function InstitutionsBrowser() {
  const [loaded, reload] = useAllProgrammes();
  const { m } = useI18n();
  if (loaded.status === "loading") return <p className="text-sm text-muted" role="status" aria-busy="true">{m.pages.programmes.loading}</p>;
  if (loaded.status === "error") {
    return <EmptyState title={m.catalogue.loadError} action={<Button variant="secondary" onClick={reload}>{m.common.tryAgain}</Button>}>{loaded.error.message}</EmptyState>;
  }
  return <InstitutionList entries={loaded.data} />;
}

function InstitutionList({ entries }: { entries: CatalogueEntry[] }) {
  const t = useI18n();
  const { m } = t;
  const c = m.catalogue;
  const n = m.institutions;
  const [query, setQuery] = useState("");
  const [countries, setCountries] = useState<string[]>([]);
  const [origin, setOrigin] = useState<"all" | "withPrograms">("all");
  const [page, setPage] = useState(1);
  const [showFilters, setShowFilters] = useState(false);
  const institutions = useMemo(() => institutionsOf(entries), [entries]);
  const allCountries = useMemo(() => institutionCountries(institutions), [institutions]);

  const q = query.trim().toLowerCase();
  const match = (i: Institution, skip?: "country" | "origin") =>
    (skip === "country" || countries.length === 0 || countries.includes(i.country)) &&
    (skip === "origin" || origin === "all" || programsOf(entries, i.id).length > 0) &&
    (!q || `${i.name} ${i.country}`.toLowerCase().includes(q));

  const rows = useMemo(
    () => institutions.filter((i) => match(i)).sort((a, b) => a.name.localeCompare(b.name)),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [q, countries, origin],
  );
  const pages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
  const current = Math.min(page, pages);
  const shown = rows.slice((current - 1) * PAGE_SIZE, current * PAGE_SIZE);
  const countryCount = (c: string) => institutions.filter((i) => i.country === c && match(i, "country")).length;
  const active = countries.length + (origin === "all" ? 0 : 1);
  const reset = () => { setCountries([]); setOrigin("all"); setQuery(""); setPage(1); };
  const change = <T,>(set: (v: T) => void) => (v: T) => { set(v); setPage(1); };

  return (
    <div>
      <div className="flex flex-wrap items-center gap-3">
        <label className="relative block min-w-0 flex-1 basis-72">
          <span className="sr-only">{n.search}</span>
          <span className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-muted"><IconSearch size={18} /></span>
          <input type="search" value={query} onChange={(e) => change(setQuery)(e.target.value)} placeholder={n.searchHint} className="w-full rounded-full border border-line bg-surface py-3 pl-11 pr-4 text-sm shadow-[var(--shadow)] transition-colors focus:border-primary" />
        </label>
        <button type="button" onClick={() => setShowFilters((s) => !s)} aria-expanded={showFilters} className="press inline-flex items-center gap-2 rounded-full border border-line bg-surface px-4 py-2.5 text-sm font-medium lg:hidden">
          <IconFilter size={16} /> {c.filters}{active ? ` (${active})` : ""}
        </button>
      </div>

      <div className="mt-5 grid gap-6 lg:grid-cols-[17rem_minmax(0,1fr)]">
        <aside aria-label={c.filters} className={`${showFilters ? "block" : "hidden"} self-start rounded-[20px] lg:sticky lg:top-6 lg:max-h-[calc(100dvh-3rem)] lg:overflow-y-auto lg:overscroll-contain border border-line bg-surface px-5 py-2 shadow-[var(--shadow)] lg:block`}>
          <div className="flex items-center justify-between py-3">
            <h2 className="font-semibold">{c.filters}</h2>
            {active || query ? <button type="button" onClick={reset} className="text-sm font-medium text-primary hover:underline">{c.clear}</button> : null}
          </div>
          <FilterGroup title={n.programmes}>
            <Option type="radio" name="origin" label={n.all} checked={origin === "all"} onChange={() => change(setOrigin)("all")} />
            <Option type="radio" name="origin" label={n.withProgrammes} checked={origin === "withPrograms"} onChange={() => change(setOrigin)("withPrograms")} />
          </FilterGroup>
          <FilterGroup title={c.country}>
            <div className="space-y-1">
              {allCountries.map((k) => (
                <Option key={k} type="checkbox" name="country" label={k} count={countryCount(k)} checked={countries.includes(k)} onChange={() => change(setCountries)(countries.includes(k) ? countries.filter((x) => x !== k) : [...countries, k])} />
              ))}
            </div>
          </FilterGroup>
        </aside>

        <section aria-label={n.list} className="min-w-0">
          <p className="mb-3 text-sm text-muted" aria-live="polite">{t.p(rows.length, n.count)}</p>
          {rows.length === 0 ? (
            <EmptyState title={n.noMatch} action={<button type="button" onClick={reset} className="btn rounded-full border border-line bg-surface px-5 py-2 text-sm font-semibold hover:bg-surface-2">{c.clear}</button>}>{n.noMatchText}</EmptyState>
          ) : (
            <ul className="space-y-3">
              {shown.map((i) => <InstitutionRow key={i.id} i={i} entries={entries} />)}
            </ul>
          )}
          {pages > 1 ? (
            <nav aria-label={n.pages} className="mt-6 flex items-center justify-between gap-3 text-sm">
              <button type="button" disabled={current === 1} onClick={() => setPage(current - 1)} className="press rounded-full border border-line bg-surface px-4 py-2 font-medium disabled:opacity-50">{n.previous}</button>
              <span className="text-muted">{t.f(n.pageOf, { page: current, pages, from: (current - 1) * PAGE_SIZE + 1, to: Math.min(current * PAGE_SIZE, rows.length) })}</span>
              <button type="button" disabled={current === pages} onClick={() => setPage(current + 1)} className="press rounded-full border border-line bg-surface px-4 py-2 font-medium disabled:opacity-50">{n.next}</button>
            </nav>
          ) : null}
          <p className="mt-6 text-xs text-muted">
            {n.pilotNote}
          </p>
        </section>
      </div>
    </div>
  );
}
