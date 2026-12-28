"use client";

import Link from "next/link";
import { useState } from "react";
import { groupApplications, removeApplication, type Application } from "@/lib/tracker-api";
import { messageOf, useApplications } from "@/lib/use-applications";
import { StatusControl } from "./application-status";
import { Button, Callout, EmptyState, LinkButton, PageHeader } from "./ui";

/** The applicant's shortlist and the status of every application, from the API. */
export function ApplicationsList() {
  const { state, token, reload, replace, remove } = useApplications();
  const [problem, setProblem] = useState<string | null>(null);

  async function drop(app: Application) {
    if (!token) return;
    setProblem(null);
    try {
      await removeApplication(app.id, token);
      remove(app.id);
    } catch (e) {
      setProblem(messageOf(e, "The application could not be removed."));
    }
  }

  const header = (
    <PageHeader
      title="Applications"
      subtitle="Your shortlist and the status of each application. Tasks are in the Roadmap. Submit on each university's official website."
      actions={<LinkButton href="/programs" variant="secondary">Add programmes</LinkButton>}
    />
  );

  if (state.status === "loading") return <div>{header}<p className="text-sm text-muted" role="status" aria-busy="true">Loading your applications…</p></div>;
  if (state.status === "signed-out") return <div>{header}<Callout>Sign in to see your applications.</Callout></div>;
  if (state.status === "error") {
    return <div>{header}<EmptyState title="Your applications could not be loaded" action={<Button variant="secondary" onClick={reload}>Try again</Button>}>{state.message}</EmptyState></div>;
  }
  if (state.items.length === 0) {
    return (
      <div>
        {header}
        <EmptyState title="Your shortlist is empty" action={<LinkButton href="/programs">Browse programmes</LinkButton>}>
          Open a programme and choose &quot;Add to my shortlist&quot;.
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
          <LinkButton href={`/app/applications/${a.programme.slug}`}>Open application</LinkButton>
          {a.status === "shortlisted" || a.status === "withdrawn" ? <Button variant="ghost" onClick={() => drop(a)}>Remove</Button> : null}
        </div>
      </div>
      <div className="mt-4">{token ? <StatusControl app={a} token={token} onChanged={replace} /> : null}</div>
    </li>
  );

  return (
    <div>
      {header}
      {problem ? <div className="mb-4"><Callout tone="warn" title="Not saved">{problem}</Callout></div> : null}
      <ul className="stagger space-y-4">{open.map(card)}</ul>
      {closed.length ? (
        <>
          <h2 className="mb-3 mt-8 text-sm font-semibold text-muted">Finished or withdrawn</h2>
          <ul className="space-y-4">{closed.map(card)}</ul>
        </>
      ) : null}
    </div>
  );
}
