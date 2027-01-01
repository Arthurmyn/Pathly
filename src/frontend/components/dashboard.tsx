"use client";

import Link from "next/link";
import { useI18n } from "@/lib/i18n/store";
import { completeness } from "@/lib/profile-fields";
import { useAuth } from "@/lib/auth/store";
import { attentionCount, loadWorkspace } from "@/lib/workspace";
import { useLoad } from "@/lib/use-catalogue";
import { useAppState } from "./app-state";
import { OutcomeBar } from "./outcome-bar";
import { ProgressRing } from "./rail";
import { hasProfileData } from "./profile-utils";
import { Button, Callout, Card, EmptyState, LinkButton, PageHeader } from "./ui";

export function Dashboard() {
  const { profile } = useAppState();
  const { session } = useAuth();
  const token = session?.token ?? "";
  const t = useI18n();
  const d = t.m.dashboard;
  const hasProfile = hasProfileData(profile);
  const { filled, total, percent } = completeness(profile);

  // Everything below is read from the API: the shortlist, the eligibility report and the plan of each application.
  const [loaded, reload] = useLoad(token, (signal) => loadWorkspace(token, undefined, signal));
  const cards = loaded.status === "ready" ? loaded.data : [];

  const nextActions = cards
    .flatMap((c) => (c.plan?.tasks ?? []).filter((x) => !x.done && x.blockedBy.length === 0).map((x) => ({ ...x, program: c.name, slug: c.slug })))
    .sort((a, b) => (a.dueDate ?? "9999").localeCompare(b.dueDate ?? "9999"))
    .slice(0, 3);
  const attention = cards
    .map((c) => ({ ...c, attention: attentionCount(c) }))
    .filter((c) => c.attention > 0);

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

  if (loaded.status === "loading") {
    return <div><PageHeader title={d.title} subtitle={d.subtitle} /><p className="text-sm text-muted" role="status" aria-busy="true">{d.loading}</p></div>;
  }
  if (loaded.status === "error") {
    return (
      <div>
        <PageHeader title={d.title} subtitle={d.subtitle} />
        <EmptyState title={d.loadError} action={<Button variant="secondary" onClick={reload}>{t.m.common.tryAgain}</Button>}>{loaded.error.message}</EmptyState>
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
              <li key={c.slug}><Link href={`/programs/${c.slug}`} className="underline">{c.name}</Link>: {t.p(c.attention, d.items)}</li>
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
                  <Link href={`/app/applications/${c.slug}`} className="font-semibold hover:underline">{c.name}</Link>
                  <div className="mt-3"><OutcomeBar summary={c.report.counts} /></div>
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
