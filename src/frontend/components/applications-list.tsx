"use client";

import Link from "next/link";
import { useI18n } from "@/lib/i18n/store";
import { evaluateProgram, summarize } from "@/lib/eligibility";
import { getProgram, getUniversity } from "@/lib/catalogue";
import { effectiveStatus } from "@/lib/status";
import { useAppState } from "./app-state";
import { StatusBadge } from "./badges";
import { OutcomeBar } from "./outcome-bar";
import { Button, EmptyState, LinkButton, PageHeader } from "./ui";

export function ApplicationsList() {
  const state = useAppState();
  const { shortlist, today, profile } = state;
  const t = useI18n();
  const a = t.m.applications;

  return (
    <div>
      <PageHeader
        title={a.title}
        subtitle={a.subtitle}
        actions={<LinkButton href="/programs" variant="secondary">{a.add}</LinkButton>}
      />
      {shortlist.length === 0 ? (
        <EmptyState title={a.empty} action={<LinkButton href="/programs">{a.browse}</LinkButton>}>
          {a.emptyText}
        </EmptyState>
      ) : (
        <ul className="stagger space-y-4">
          {shortlist.map((slug) => {
            const program = getProgram(slug);
            if (!program) return null;
            const uni = getUniversity(program.universityId)!;
            const reqs = state.requirementsFor(slug);
            const results = evaluateProgram(profile, reqs, today, t);
            const summary = summarize(results, t);
            const dStatus = effectiveStatus(program.deadline, today);
            return (
              <li key={slug} className="rounded-[20px] border border-line bg-surface shadow-[var(--shadow)] p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-semibold"><Link href={`/app/applications/${slug}`} className="hover:underline">{program.name}</Link></h2>
                    <p className="text-sm text-muted">{uni.name} · {uni.country}</p>
                  </div>
                  <div className="flex items-center gap-2 text-sm">
                    <span className="text-muted">{a.deadline}</span>
                    <strong>{dStatus === "verified" ? t.date(program.deadline.date) : a.notVerified}</strong>
                    <StatusBadge status={dStatus} quiet />
                  </div>
                </div>
                <div className="mt-4"><OutcomeBar summary={summary} /></div>
                <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                  <p className="text-sm text-muted">{state.enrolled.includes(slug) ? a.enrolled : summary.sentence}</p>
                  <div className="flex gap-2">
                    <LinkButton href={`/app/applications/${slug}`}>{a.open}</LinkButton>
                    <Button variant="ghost" onClick={() => state.toggleShortlist(slug)}>{a.remove}</Button>
                  </div>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
