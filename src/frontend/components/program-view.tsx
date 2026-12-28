"use client";

import { useI18n } from "@/lib/i18n/store";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { evaluateProgram, summarize } from "@/lib/eligibility";
import type { CatalogueProgramme } from "@/lib/catalogue-api";
import { useProgramme } from "@/lib/use-catalogue";
import { addToShortlist, removeApplication } from "@/lib/tracker-api";
import { messageOf, useApplications } from "@/lib/use-applications";
import { effectiveStatus } from "@/lib/status";
import type { Requirement } from "@/lib/types";
import { useAppState } from "./app-state";
import { StatusBadge } from "./badges";
import { DeadlineLine } from "./deadline-line";
import { OutcomeBar } from "./outcome-bar";
import { PillTabs } from "./pill-tabs";
import { BookmarkButton, StatsCard, TitleRow, UniversityCard } from "./page-hero";
import { hasProfileData } from "./profile-utils";
import { RailCard, SourceList } from "./rail";
import { sourcesFor } from "./rail-data";
import { RequirementRow } from "./requirement-row";
import { SourceChip } from "./source-chip";
import { Button, Callout, Card, EmptyState, LinkButton, Tag } from "./ui";

type Tab = "requirements" | "deadlines" | "about";

/** Loads the programme from the API and shows it, or says why it cannot. */
export function ProgramView({ slug }: { slug: string }) {
  const [loaded, reload] = useProgramme(slug);
  const { m } = useI18n();
  const t = m.programme;
  if (loaded.status === "loading") return <div><h1 className="sr-only">{m.nav.programme}</h1><p className="text-sm text-muted" role="status" aria-busy="true">{t.loading}</p></div>;
  if (loaded.status === "error") {
    return (
      <EmptyState level={1} title={t.loadError} action={<Button variant="secondary" onClick={reload}>{m.common.tryAgain}</Button>}>
        {loaded.error.message}
      </EmptyState>
    );
  }
  if (!loaded.data) {
    return (
      <EmptyState level={1} title={t.notFound} action={<LinkButton href="/programs" variant="secondary">{t.all}</LinkButton>}>
        {t.notFoundText}
      </EmptyState>
    );
  }
  return <ProgramDetail entry={loaded.data} />;
}

function ProgramDetail({ entry }: { entry: CatalogueProgramme }) {
  const state = useAppState();
  const t = useI18n();
  const { m } = t;
  const pv = m.programme;
  const router = useRouter();
  const [tab, setTab] = useState<Tab>("requirements");
  const { program, university: uni, requirements: reqs } = entry;
  const slug = program.slug;
  const { today, role, profile } = state;

  const showResults = role === "applicant" && hasProfileData(profile);
  const results = useMemo(() => (showResults ? evaluateProgram(profile, reqs, today) : []), [showResults, profile, reqs, today]);
  const summary = summarize(results);
  const byId = new Map(results.map((r) => [r.requirementId, r]));

  const verified = reqs.filter((r) => effectiveStatus(r, today) === "verified").length;
  const groups = useMemo(() => {
    const map = new Map<string, Requirement[]>();
    for (const r of reqs) map.set(r.pathway, [...(map.get(r.pathway) ?? []), r]);
    return Array.from(map.entries());
  }, [reqs]);

  const lastChecked = reqs.map((r) => r.verifiedAt).filter(Boolean).sort().pop() ?? null;
  // The shortlist is the applicant's applications on the server (DIP-65)
  const tracker = useApplications();
  const mine = tracker.state.status === "ready" ? tracker.state.items.find((a) => a.programme.slug === slug) : undefined;
  const inShortlist = mine !== undefined;
  const [shortlistProblem, setShortlistProblem] = useState<string | null>(null);

  async function toggleShortlist(): Promise<boolean> {
    if (!tracker.token) return false;
    setShortlistProblem(null);
    try {
      if (mine) await removeApplication(mine.id, tracker.token);
      else await addToShortlist(entry.apiId, tracker.token);
      tracker.reload();
      return true;
    } catch (e) {
      setShortlistProblem(messageOf(e, m.tracker.shortlistError));
      return false;
    }
  }

  async function startRoadmap() {
    if (inShortlist || (await toggleShortlist())) router.push("/app/roadmap");
  }

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-6 xl:grid-cols-[minmax(0,1fr)_21rem]">
      <div className="min-w-0">
        <TitleRow title={program.name}>
          {role === "applicant" ? <BookmarkButton saved={inShortlist} onToggle={toggleShortlist} /> : null}
          {shortlistProblem ? <p role="alert" className="text-sm text-danger">{shortlistProblem}</p> : null}
        </TitleRow>
        <div className="mb-4 flex flex-wrap gap-2">
          <Tag>{m.level[program.level]}</Tag>
          <Tag>{program.field}</Tag>
          <Tag>{t.f(pv.taughtIn, { language: program.language })}</Tag>
        </div>

        <div className="mb-6 grid gap-4 lg:grid-cols-[20rem_minmax(0,1fr)]">
          <UniversityCard uni={uni}>
            <a href={program.officialUrl} target="_blank" rel="noreferrer noopener" className="inline-flex min-h-10 items-center justify-center rounded-full border border-line bg-surface px-5 py-2 text-sm font-semibold hover:bg-surface-2">{pv.officialPage}</a>
          </UniversityCard>
          <StatsCard program={program} verified={verified} total={reqs.length} lastChecked={lastChecked} today={today} />
        </div>

        <PillTabs<Tab>
          label={pv.sections}
          value={tab}
          onChange={setTab}
          tabs={[
            { id: "requirements", label: pv.requirements, count: reqs.length },
            { id: "deadlines", label: pv.deadlines, count: 1 },
            { id: "about", label: pv.about },
          ]}
        />

        <div className="mt-5">
          {tab === "requirements" ? (
            <div role="tabpanel" id="panel-requirements" aria-labelledby="tab-requirements" className="space-y-6">
              {groups.length === 0 ? <Callout>{pv.noRequirements}</Callout> : null}
              {groups.map(([pathway, list]) => (
                <section key={pathway} aria-label={pathway}>
                  <h2 className="mb-2 text-[11px] font-medium uppercase tracking-[0.08em] text-muted">{pathway}</h2>
                  <ul className="divide-y divide-line overflow-hidden rounded-[20px] border border-line bg-surface shadow-[var(--shadow)]">
                    {list.map((r) => (
                      <RequirementRow key={r.id} requirement={r} today={today} result={byId.get(r.id)} />
                    ))}
                  </ul>
                </section>
              ))}
              {program.facts && program.facts.length > 0 ? (
                <section aria-label={pv.facts}>
                  <h2 className="mb-2 text-[11px] font-medium uppercase tracking-[0.08em] text-muted">{pv.factsTitle}</h2>
                  <ul className="divide-y divide-line overflow-hidden rounded-[20px] border border-line bg-surface shadow-[var(--shadow)]">
                    {program.facts.map((f) => (
                      <li key={f.key} className="px-4 py-3">
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div className="min-w-0 flex-1">
                            <p className="font-medium">{f.label}</p>
                            <p className="mt-0.5 text-sm">{f.text}</p>
                            <p className="mt-1 text-xs text-muted">“{f.quote}”</p>
                            <div className="mt-1.5"><SourceChip source={f.source} date={f.verifiedAt ?? null} /></div>
                          </div>
                          <StatusBadge status={effectiveStatus({ status: f.status, source: f.source, validUntil: f.validUntil ?? null }, today)} quiet />
                        </div>
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null}
            </div>
          ) : null}

          {tab === "deadlines" ? (
            <div role="tabpanel" id="panel-deadlines" aria-labelledby="tab-deadlines" className="space-y-4">
              <Card><DeadlineLine deadline={program.deadline} today={today} /></Card>
              <Callout>{pv.deadlineNote}</Callout>
            </div>
          ) : null}

          {tab === "about" ? (
            <div role="tabpanel" id="panel-about" aria-labelledby="tab-about" className="space-y-3">
              <Card>
                <p>{program.summary}</p>
                <p className="mt-3 text-sm text-muted">{pv.notReplace}</p>
              </Card>
            </div>
          ) : null}
        </div>
      </div>

      <aside className="space-y-4" aria-label={pv.summary}>
        {showResults ? (
          <>
            <RailCard label={pv.eligibility}>
              <p className="text-sm text-muted">{summary.sentence}</p>
              <div className="mt-3"><OutcomeBar summary={summary} /></div>
              <div className="mt-4 flex flex-col gap-2">
                <Button onClick={startRoadmap}>{inShortlist ? pv.openRoadmap : pv.createRoadmap}</Button>
              </div>
            </RailCard>
          </>
        ) : role === "applicant" ? (
          <RailCard label={pv.eligibility}>
            <p className="text-sm text-muted">{pv.addBackground}</p>
            <div className="mt-3 flex flex-col gap-2">
              <LinkButton href="/app/profile">{pv.fillProfile}</LinkButton>
              <Link href="/app/onboarding" className="text-center text-sm font-medium text-primary hover:underline">{pv.orAi}</Link>
            </div>
          </RailCard>
        ) : (
          <RailCard label={pv.eligibility}>
            <p className="text-sm text-muted">{pv.signInFirst}</p>
            <div className="mt-3"><LinkButton href="/register">{pv.build}</LinkButton></div>
          </RailCard>
        )}

        {effectiveStatus(program.deadline, today) !== "verified" ? (
          <Callout tone="warn" title={pv.deadlineNotVerified}>{pv.deadlineNotVerifiedText}</Callout>
        ) : null}

        <RailCard label={pv.sources}><SourceList items={sourcesFor(reqs, t)} /></RailCard>
      </aside>
    </div>
  );
}
