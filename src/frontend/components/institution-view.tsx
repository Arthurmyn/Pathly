"use client";

import Link from "next/link";
import { useI18n } from "@/lib/i18n/store";
import type { CatalogueEntry } from "@/lib/catalogue-api";
import { hostOf, institutionsOf, programsOf, type Institution } from "@/lib/institutions";
import { useAllProgrammes } from "@/lib/use-catalogue";
import { InstitutionTile } from "./institutions-browser";
import { Button, EmptyState, LinkButton, Tag } from "./ui";

/** One university and its programmes, from the API; it says so when the API has no such university. */
export function InstitutionView({ id }: { id: string }) {
  const [loaded, reload] = useAllProgrammes();
  const { m } = useI18n();
  if (loaded.status === "loading") return <div><h1 className="sr-only">{m.nav.institutions}</h1><p className="text-sm text-muted" role="status" aria-busy="true">{m.pages.programmes.loading}</p></div>;
  if (loaded.status === "error") {
    return <EmptyState level={1} title={m.catalogue.loadError} action={<Button variant="secondary" onClick={reload}>{m.common.tryAgain}</Button>}>{loaded.error.message}</EmptyState>;
  }
  const institutions = institutionsOf(loaded.data);
  if (!institutions.some((x) => x.id === id)) {
    return <EmptyState level={1} title={m.institutions.noProgrammes} action={<LinkButton href="/institutions" variant="secondary">{m.institutions.back}</LinkButton>}>{m.institutions.noProgrammesText}</EmptyState>;
  }
  return <InstitutionDetail id={id} institutions={institutions} entries={loaded.data} />;
}

function InstitutionDetail({ id, institutions, entries }: { id: string; institutions: Institution[]; entries: CatalogueEntry[] }) {
  const { m, f } = useI18n();
  const n = m.institutions;
  const i = institutions.find((x) => x.id === id)!;
  const programs = programsOf(entries, id);
  const same = institutions.filter((x) => x.country === i.country && x.id !== i.id);
  return (
    <div className="max-w-4xl">
      <div className="flex items-start gap-4">
        <InstitutionTile name={i.name} size={72} />
        <div className="min-w-0">
          <h1 className="text-[28px] font-medium leading-tight tracking-tight">{i.name}</h1>
          <p className="mt-1 text-sm text-muted">{i.city ? `${i.city}, ` : ""}{i.country}</p>
        </div>
      </div>

      <section className="mt-8 rounded-[20px] border border-line bg-surface p-5 shadow-[var(--shadow)]" aria-labelledby="about">
        <h2 id="about" className="font-semibold">{n.about}</h2>
        <dl className="mt-3 grid gap-x-8 gap-y-3 text-sm sm:grid-cols-[9rem_1fr]">
          <dt className="text-muted">{n.country}</dt><dd>{i.country}</dd>
          {i.city ? <><dt className="text-muted">{n.city}</dt><dd>{i.city}</dd></> : null}
          <dt className="text-muted">{n.website}</dt>
          <dd>{i.websiteUrl ? <a href={i.websiteUrl} target="_blank" rel="noreferrer noopener" className="text-primary underline-offset-2 hover:underline">{hostOf(i.websiteUrl)}</a> : <span className="text-muted">{n.notStored}</span>}</dd>
          <dt className="text-muted">{n.source}</dt>
          <dd>{n.sourceText}</dd>
        </dl>
        <p className="mt-4 text-sm leading-relaxed">
          {i.city ? f(n.isInCity, { name: i.name, city: i.city, country: i.country }) : f(n.isIn, { name: i.name, country: i.country })}
        </p>
        <p className="mt-2 text-xs text-muted">{n.onlySources}</p>
      </section>

      <section className="mt-6" aria-labelledby="progs">
        <h2 id="progs" className="mb-3 text-lg font-semibold">{n.inPathly}</h2>
        {programs.length === 0 ? (
          <EmptyState title={n.noProgrammes} action={<LinkButton href="/institutions" variant="secondary">{n.back}</LinkButton>}>
            {n.noProgrammesText}
          </EmptyState>
        ) : (
          <div className="space-y-5">
            {(["bachelor", "master", "phd"] as const).map((level) => {
              const group = programs.filter((p) => p.level === level);
              if (group.length === 0) return null;
              return (
                <div key={level}>
                  <h3 className="mb-2 text-sm font-semibold uppercase tracking-wide text-muted">{m.level[level]}</h3>
                  <ul className="space-y-3">
                    {group.map((p) => (
                      <li key={p.slug}>
                        <Link href={`/programs/${p.slug}`} className="lift flex flex-wrap items-center justify-between gap-3 rounded-[20px] border border-line bg-surface p-4 shadow-[var(--shadow)] hover:border-primary">
                          <span className="font-semibold">{p.name}</span>
                          <span className="flex flex-wrap gap-2"><Tag>{p.field}</Tag><Tag>{p.format}</Tag></span>
                        </Link>
                      </li>
                    ))}
                  </ul>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {same.length > 0 ? (
        <section className="mt-8" aria-labelledby="more">
          <h2 id="more" className="mb-3 text-lg font-semibold">{f(n.moreIn, { country: i.country })}</h2>
          <ul className="grid gap-2 sm:grid-cols-2">
            {same.slice(0, 8).map((x) => (
              <li key={x.id}><Link href={`/institutions/${x.id}`} className="block rounded-2xl border border-line bg-surface px-4 py-3 text-sm font-medium hover:border-primary">{x.name}</Link></li>
            ))}
          </ul>
          {same.length > 8 ? <p className="mt-2 text-sm text-muted">{f(n.andMore, { n: same.length - 8 })} <Link href="/institutions" className="text-primary hover:underline">{n.browseAll}</Link></p> : null}
        </section>
      ) : null}
    </div>
  );
}
