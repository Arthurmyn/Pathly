"use client";

import Link from "next/link";
import { useMemo } from "react";
import { useI18n } from "@/lib/i18n/store";
import { evaluateProgram, summarize } from "@/lib/eligibility";
import { getProgram } from "@/lib/catalogue";
import { completeness } from "@/lib/profile-fields";
import { generateRoadmap } from "@/lib/roadmap";
import { effectiveStatus } from "@/lib/status";
import { useAppState } from "./app-state";
import { OutcomeBar } from "./outcome-bar";
import { ProgressRing } from "./rail";
import { hasProfileData } from "./profile-utils";
import { Callout, Card, EmptyState, LinkButton, PageHeader } from "./ui";

export function Dashboard() {
  const state = useAppState();
  const { profile, today, shortlist } = state;
  const t = useI18n();
  const d = t.m.dashboard;
  const hasProfile = hasProfileData(profile);
  const { filled, total, percent } = completeness(profile);

  const cards = useMemo(
    () =>
      shortlist.flatMap((slug) => {
        const program = getProgram(slug);
        if (!program) return [];
        const reqs = state.requirementsFor(slug);
        const results = evaluateProgram(profile, reqs, today, t);
        const tasks = generateRoadmap(program, reqs, results, today, t);
        const done = state.done[slug] ?? [];
        const attention = reqs.filter((r) => ["stale", "conflict", "missing"].includes(effectiveStatus(r, today))).length;
        return [{ slug, program, summary: summarize(results, t), next: tasks.filter((x) => !done.includes(x.id) && x.dependsOn.every((dep) => done.includes(dep))), attention }];
      }),
    [shortlist, profile, today, state, t],
  );

  const nextActions = cards
    .flatMap((c) => c.next.map((x) => ({ ...x, program: c.program.name, slug: c.slug })))
    .sort((a, b) => (a.dueDate ?? "9999").localeCompare(b.dueDate ?? "9999"))
    .slice(0, 3);
  const attention = cards.filter((c) => c.attention > 0);

  if (!hasProfile) {
    return (
      <div>
        <PageHeader title={d.welcome} subtitle={d.welcomeText} />
        <EmptyState
          title={d.emptyProfile}
          action={
            <div className="flex flex-wrap justify-center gap-2">
              <LinkButton href="/app/onboarding">{d.startAi}</LinkButton>
              <LinkButton href="/app/profile" variant="secondary">{d.fillProfile}</LinkButton>
            </div>
          }
        >
          {d.unknownUntil}
        </EmptyState>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader title={d.title} subtitle={d.subtitle} />

      <section aria-labelledby="next">
        <h2 id="next" className="mb-3 text-lg font-semibold">{d.next}</h2>
        {nextActions.length === 0 ? (
          <EmptyState title={d.noActions} action={<LinkButton href="/programs">{d.choose}</LinkButton>}>{d.noActionsText}</EmptyState>
        ) : (
          <ul className="stagger space-y-2">
            {nextActions.map((x) => (
              <li key={`${x.slug}-${x.id}`} className="rounded-[20px] border border-line bg-surface shadow-[var(--shadow)] px-4 py-3">
                <p className="font-medium">{x.title}</p>
                <p className="text-sm text-muted">{x.program} · {x.dueDate ? t.f(d.due, { date: t.date(x.dueDate) }) : d.datePending} · {x.reason}</p>
                <Link href="/app/roadmap" className="mt-1 inline-block text-sm text-primary hover:underline">{d.openRoadmap}</Link>
              </li>
            ))}
          </ul>
        )}
      </section>

      {attention.length > 0 ? (
        <Callout tone="warn" title={d.attention}>
          {d.attentionText}
          <ul className="mt-1 list-disc pl-5">
            {attention.map((c) => (
              <li key={c.slug}><Link href={`/programs/${c.slug}`} className="underline">{c.program.name}</Link>: {t.p(c.attention, d.items)}</li>
            ))}
          </ul>
        </Callout>
      ) : null}

      <section aria-labelledby="short" className="grid gap-4 lg:grid-cols-[1fr_16rem]">
        <div>
          <h2 id="short" className="mb-3 text-lg font-semibold">{d.shortlist}</h2>
          {cards.length === 0 ? (
            <EmptyState title={d.nothing} action={<LinkButton href="/programs">{d.browse}</LinkButton>} />
          ) : (
            <ul className="space-y-3">
              {cards.map((c) => (
                <li key={c.slug} className="rounded-[20px] border border-line bg-surface shadow-[var(--shadow)] p-4">
                  <Link href={`/app/applications/${c.slug}`} className="font-semibold hover:underline">{c.program.name}</Link>
                  <div className="mt-3"><OutcomeBar summary={c.summary} /></div>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div>
          <h2 className="mb-3 text-lg font-semibold">{d.profile}</h2>
          <Card>
            <div className="flex items-center gap-4">
              <ProgressRing percent={percent} size={56} />
              <p className="text-sm text-muted">{t.f(d.filled, { filled, total })}</p>
            </div>
            <div className="mt-4"><LinkButton href="/app/profile" variant="secondary">{d.editProfile}</LinkButton></div>
          </Card>
        </div>
      </section>
    </div>
  );
}
