"use client";

import Link from "next/link";
import { useState } from "react";
import { useI18n } from "@/lib/i18n/store";
import { groupApplications, removeApplication, type Application } from "@/lib/tracker-api";
import { messageOf, useApplications } from "@/lib/use-applications";
import { StatusControl } from "./application-status";
import { Button, Callout, EmptyState, LinkButton, PageHeader } from "./ui";

/** The applicant's shortlist and the status of every application, from the API. */
export function ApplicationsList() {
  const { state, token, reload, replace, remove } = useApplications();
  const [problem, setProblem] = useState<string | null>(null);
  const { m } = useI18n();
  const t = m.applications;

  async function drop(app: Application) {
    if (!token) return;
    setProblem(null);
    try {
      await removeApplication(app.id, token);
      remove(app.id);
    } catch (e) {
      setProblem(messageOf(e, t.removeError));
    }
  }

  const header = (
    <PageHeader
      title={t.title}
      subtitle={t.subtitle}
      actions={<LinkButton href="/programs" variant="secondary">{t.add}</LinkButton>}
    />
  );

  if (state.status === "loading") return <div>{header}<p className="text-sm text-muted" role="status" aria-busy="true">{t.loading}</p></div>;
  if (state.status === "signed-out") return <div>{header}<Callout>{t.signIn}</Callout></div>;
  if (state.status === "error") {
    return <div>{header}<EmptyState title={t.loadError} action={<Button variant="secondary" onClick={reload}>{m.common.tryAgain}</Button>}>{state.message || null}</EmptyState></div>;
  }
  if (state.items.length === 0) {
    return (
      <div>
        {header}
        <EmptyState title={t.empty} action={<LinkButton href="/programs">{t.browse}</LinkButton>}>
          {t.emptyText}
        </EmptyState>
      </div>
    );
  }

  const { open, closed } = groupApplications(state.items);
  const card = (a: Application) => (
    <li key={a.id} className="rounded-[20px] border border-line bg-surface p-5 shadow-[var(--shadow)]">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold"><Link href={`/app/applications/${a.programme.slug}`} className="hover:underline">{a.programme.name}</Link></h2>
          <p className="text-sm text-muted">{a.programme.university} · {a.programme.country}</p>
        </div>
        <div className="flex gap-2">
          <LinkButton href={`/app/applications/${a.programme.slug}`}>{t.open}</LinkButton>
          {a.status === "shortlisted" || a.status === "withdrawn" ? <Button variant="ghost" onClick={() => drop(a)}>{t.remove}</Button> : null}
        </div>
      </div>
      <div className="mt-4">{token ? <StatusControl app={a} token={token} onChanged={replace} /> : null}</div>
    </li>
  );

  return (
    <div>
      {header}
      {problem ? <div className="mb-4"><Callout tone="warn" title={m.tracker.notSaved}>{problem}</Callout></div> : null}
      <ul className="stagger space-y-4">{open.map(card)}</ul>
      {closed.length ? (
        <>
          <h2 className="mb-3 mt-8 text-sm font-semibold text-muted">{t.finished}</h2>
          <ul className="space-y-4">{closed.map(card)}</ul>
        </>
      ) : null}
    </div>
  );
}
