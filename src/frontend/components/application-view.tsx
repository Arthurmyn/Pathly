"use client";

import { useI18n } from "@/lib/i18n/store";
import { useState } from "react";
import type { CatalogueProgramme } from "@/lib/catalogue-api";
import { useAllProgrammes, useProgramme } from "@/lib/use-catalogue";
import { effectiveStatus } from "@/lib/status";
import { useAppState } from "./app-state";
import { ApplicationChecklist, ApplicationTracker } from "./application-checklist";
import { DeadlineLine } from "./deadline-line";
import { EligibilityReport } from "./eligibility-report";
import { IconChat } from "./icons";
import { PillTabs } from "./pill-tabs";
import { ShareButton, TitleRow, UniversityCard } from "./page-hero";
import { RailCard, RelatedList, SourceList } from "./rail";
import { relatedFor, sourcesFor } from "./rail-data";
import { Button, Callout, Card, EmptyState, LinkButton, Tag } from "./ui";
import { StatusBadge } from "./badges";

type Tab = "eligibility" | "checklist" | "deadline";

/** The application page: the programme comes from the API, and says so when it cannot be loaded. */
export function ApplicationView({ slug }: { slug: string }) {
  const [loaded, reload] = useProgramme(slug);
  const { m } = useI18n();
  if (loaded.status === "loading") return <div><h1 className="sr-only">{m.nav.programme}</h1><p className="text-sm text-muted" role="status" aria-busy="true">{m.programme.loading}</p></div>;
  if (loaded.status === "error") {
    return <EmptyState level={1} title={m.programme.loadError} action={<Button variant="secondary" onClick={reload}>{m.common.tryAgain}</Button>}>{loaded.error.message}</EmptyState>;
  }
  if (!loaded.data) {
    return <EmptyState level={1} title={m.programme.notFound} action={<LinkButton href="/programs" variant="secondary">{m.programme.all}</LinkButton>}>{m.programme.notFoundText}</EmptyState>;
  }
  return <ApplicationDetail slug={slug} entry={loaded.data} />;
}

function ApplicationDetail({ slug, entry }: { slug: string; entry: CatalogueProgramme }) {
  const { today } = useAppState();
  const t = useI18n();
  const a = t.m.applications;
  const [tab, setTab] = useState<Tab>("eligibility");
  const [all] = useAllProgrammes();
  const { program, university: uni, requirements: reqs } = entry;
  const dStatus = effectiveStatus(program.deadline, today);

  const tabs: { id: Tab; label: string; count?: number }[] = [
    { id: "eligibility", label: a.eligibility },
    { id: "checklist", label: a.checklist },
    { id: "deadline", label: a.deadline },
  ];

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-6 xl:grid-cols-[minmax(0,1fr)_21rem]">
      <div className="min-w-0">
        <TitleRow title={program.name}>
          <ShareButton />
        </TitleRow>
        <div className="mb-4 flex flex-wrap gap-2"><Tag>{t.m.level[program.level]}</Tag><Tag>{program.field}</Tag></div>

        <div className="mb-6 grid gap-4 lg:grid-cols-[20rem_minmax(0,1fr)]">
          <UniversityCard uni={uni}>
            <LinkButton href="/app/advisor"><IconChat size={16} /> {a.askAdvisor}</LinkButton>
            <LinkButton href={`/programs/${slug}`} variant="secondary">{a.programmePage}</LinkButton>
          </UniversityCard>
          <Card className="p-4">
            <div className="flex flex-wrap items-center gap-x-6 gap-y-2 text-sm">
              <span className="inline-flex items-center gap-2">{a.deadline} <strong>{dStatus === "verified" ? t.date(program.deadline.date) : a.notVerified}</strong><StatusBadge status={dStatus} quiet /></span>
            </div>
          </Card>
        </div>

        <>
            <PillTabs<Tab>
              label={a.sections}
              value={tab}
              onChange={setTab}
              tabs={tabs}
            />

            <div className="mt-5">
              {tab === "eligibility" ? (
                <div role="tabpanel" id="panel-eligibility" aria-labelledby="tab-eligibility">
                  <EligibilityReport slug={slug} />
                </div>
              ) : null}

              {tab === "checklist" ? (
                <div role="tabpanel" id="panel-checklist" aria-labelledby="tab-checklist">
                  <ApplicationChecklist slug={slug} />
                </div>
              ) : null}

              {tab === "deadline" ? (
                <div role="tabpanel" id="panel-deadline" aria-labelledby="tab-deadline" className="space-y-4">
                  <Card><DeadlineLine deadline={program.deadline} today={today} /></Card>
                  <Callout>{a.deadlineNote}</Callout>
                </div>
              ) : null}
            </div>
        </>
      </div>

      <aside className="space-y-4" aria-label={t.m.programme.summary}>
        <RailCard label={a.statusCard}><ApplicationTracker slug={slug} /></RailCard>
        <RailCard label={a.progress}>
          <p className="text-sm text-muted">{a.tasksIn}</p>
          <div className="mt-3"><LinkButton href="/app/roadmap" variant="secondary">{a.openRoadmap}</LinkButton></div>
        </RailCard>
        <RailCard label={t.m.programme.sources}><SourceList items={sourcesFor(reqs, t)} /></RailCard>
        <RailCard label={a.related}><RelatedList items={relatedFor(slug, all.status === "ready" ? all.data : [], t)} /></RailCard>
      </aside>
    </div>
  );
}
