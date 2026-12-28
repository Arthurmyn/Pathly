"use client";

import { useI18n } from "@/lib/i18n/store";
import { useState } from "react";
import { getProgram, getUniversity } from "@/lib/catalogue";
import { effectiveStatus } from "@/lib/status";
import { useAppState } from "./app-state";
import { ApplicationChecklist, ApplicationTracker } from "./application-checklist";
import { DeadlineLine } from "./deadline-line";
import { EligibilityReport } from "./eligibility-report";
import { IconChat } from "./icons";
import { PillTabs } from "./pill-tabs";
import { BookmarkButton, ShareButton, TitleRow, UniversityCard } from "./page-hero";
import { RailCard, RelatedList, SourceList } from "./rail";
import { relatedFor, sourcesFor } from "./rail-data";
import { Callout, Card, LinkButton, Tag } from "./ui";
import { StatusBadge } from "./badges";

type Tab = "eligibility" | "checklist" | "deadline";

export function ApplicationView({ slug }: { slug: string }) {
  const state = useAppState();
  const t = useI18n();
  const a = t.m.applications;
  const [tab, setTab] = useState<Tab>("eligibility");
  const program = getProgram(slug)!;
  const uni = getUniversity(program.universityId)!;
  const { today } = state;
  const reqs = state.requirementsFor(slug);
  const dStatus = effectiveStatus(program.deadline, today);

  const tabs: { id: Tab; label: string; count?: number }[] = [
    { id: "eligibility", label: a.eligibility },
    { id: "checklist", label: "Checklist" },
    { id: "deadline", label: a.deadline },
  ];

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-6 xl:grid-cols-[minmax(0,1fr)_21rem]">
      <div className="min-w-0">
        <TitleRow title={program.name}>
          <BookmarkButton saved={state.shortlist.includes(slug)} onToggle={() => state.toggleShortlist(slug)} />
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
        <RailCard label="Application status"><ApplicationTracker slug={slug} /></RailCard>
        <RailCard label={a.progress}>
          {state.enrolled.includes(slug) ? (
            <p className="text-sm">{a.enrolledHere}</p>
          ) : (
            <p className="text-sm text-muted">{a.tasksIn}</p>
          )}
          <div className="mt-3 flex flex-wrap gap-2">
            <LinkButton href="/app/roadmap" variant="secondary">{a.openRoadmap}</LinkButton>
            <button type="button" onClick={() => state.toggleEnrolled(slug)} className="press inline-flex min-h-10 items-center rounded-full border border-line bg-surface px-5 py-2 text-sm font-semibold hover:bg-surface-2">
              {state.enrolled.includes(slug) ? a.undoEnrolled : a.iAmEnrolled}
            </button>
          </div>
        </RailCard>
        <RailCard label={t.m.programme.sources}><SourceList items={sourcesFor(reqs, t)} /></RailCard>
        {state.enrolled.includes(slug) ? null : <RailCard label={a.related}><RelatedList items={relatedFor(slug, t)} /></RailCard>}
      </aside>
    </div>
  );
}
