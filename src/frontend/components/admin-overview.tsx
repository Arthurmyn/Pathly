"use client";

import Link from "next/link";
import { adminErrorText, QUEUE_ORDER } from "@/lib/admin-api";
import { api } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { useLoad } from "@/lib/use-catalogue";
import { StatusBadge } from "./badges";
import { Button, Callout, Card, EmptyState, LinkButton, PageHeader } from "./ui";

/**
 * Administrator overview from the API (DIP-64): how many records wait in each queue and how many
 * requirements count as Verified today.
 */
export function AdminOverview() {
  const token = useAuth().session?.token ?? null;
  const [data, reload] = useLoad(`admin-overview:${token}`, async (signal) => {
    const [queue, programmes] = await Promise.all([
      api.request("get", "/admin/queue", { token, query: { limit: 1 }, signal }),
      api.request("get", "/programs", { query: { limit: 200 }, signal }),
    ]);
    const counts = queue.counts as Record<string, number>;
    const total = programmes.items.reduce((n, p) => n + p.requirements_total, 0);
    const verified = programmes.items.reduce((n, p) => n + p.requirements_verified, 0);
    return { counts, total, verified, waiting: Object.values(counts).reduce((a, b) => a + b, 0), complete: programmes.total <= programmes.items.length };
  });

  const header = <PageHeader title="Overview" subtitle="Keep admission data verified. Conflicts come first because they block matching." actions={<LinkButton href="/admin/programmes" variant="secondary">Programmes</LinkButton>} />;
  if (data.status === "loading") return <div>{header}<p className="text-sm text-muted" aria-busy="true">Loading…</p></div>;
  if (data.status === "error") {
    return (
      <div>
        {header}
        <Callout tone="warn"><span role="alert">{adminErrorText(data.error, "load the overview")}</span></Callout>
        <div className="mt-3"><Button variant="secondary" onClick={reload}>Try again</Button></div>
      </div>
    );
  }
  const { counts, total, verified, waiting, complete } = data.data;

  return (
    <div className="space-y-6">
      {header}
      <section aria-label="Queues" className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {QUEUE_ORDER.map((s) => (
          <Link key={s} href="/admin/queue" className="rounded-[20px] border border-line bg-surface p-4 shadow-[var(--shadow)] hover:border-primary">
            <StatusBadge status={s} />
            <p className="mt-3 text-3xl font-semibold tabular-nums">{counts[s] ?? 0}</p>
            <p className="text-sm text-muted">record{counts[s] === 1 ? "" : "s"}</p>
          </Link>
        ))}
      </section>

      {total > 0 ? (
        <Card>
          <h2 className="font-semibold">Data health</h2>
          <p className="mt-1 text-sm text-muted">{verified} of {total} requirements are Verified today{complete ? "" : " (first 200 programmes)"}.</p>
          <div className="mt-3 h-2 overflow-hidden rounded-full bg-surface-2" role="img" aria-label={`${verified} of ${total} verified`}>
            <div className="h-full" style={{ width: `${(verified / total) * 100}%`, background: "var(--text)" }} />
          </div>
        </Card>
      ) : null}

      {waiting === 0 ? <EmptyState title="Everything is verified">Nothing needs attention today.</EmptyState> : null}
    </div>
  );
}
