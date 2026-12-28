"use client";

import Link from "next/link";
import { useState } from "react";
import { adminErrorText, fetchQueue, QUEUE_ORDER, queueReason, valueText, type QueueStatus } from "@/lib/admin-api";
import { api } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { formatDate } from "@/lib/dates";
import { STATUS_LABEL } from "@/lib/status";
import { useLoad } from "@/lib/use-catalogue";
import { StatusBadge } from "./badges";
import { PillTabs } from "./pill-tabs";
import { Button, Callout, EmptyState, PageHeader } from "./ui";

/** The verification queues from the API (DIP-64): records that cannot be used as facts today. */
export function AdminQueue() {
  const token = useAuth().session?.token ?? null;
  const [queue, reload] = useLoad(`queue:${token}`, (signal) => fetchQueue(api, token, signal));
  const [picked, setTab] = useState<QueueStatus | null>(null);

  const header = <PageHeader title="Verification queue" subtitle="Records that cannot be used as facts today. Open one to check the source, enter the value and change its status." />;
  if (queue.status === "loading") return <div>{header}<p className="text-sm text-muted" aria-busy="true">Loading the queues…</p></div>;
  if (queue.status === "error") {
    return (
      <div>
        {header}
        <Callout tone="warn"><span role="alert">{adminErrorText(queue.error, "load the queues")}</span></Callout>
        <div className="mt-3"><Button variant="secondary" onClick={reload}>Try again</Button></div>
      </div>
    );
  }

  const { counts, items } = queue.data;
  const count = (s: QueueStatus) => Number((counts as Record<string, number>)[s] ?? 0);
  const tab = picked ?? QUEUE_ORDER.find((s) => count(s) > 0) ?? "conflict";
  const rows = items.filter((i) => i.status === tab);

  return (
    <div>
      {header}
      <PillTabs<QueueStatus> controls={false} label="Queues" value={tab} onChange={setTab} tabs={QUEUE_ORDER.map((s) => ({ id: s, label: STATUS_LABEL[s], count: count(s) }))} />
      <div className="mt-5" />

      {rows.length === 0 ? (
        <EmptyState title={`No ${STATUS_LABEL[tab].toLowerCase()} records`}>Nothing waits in this queue today.</EmptyState>
      ) : (
        <div tabIndex={0} role="region" aria-label="Table, scrolls sideways on small screens" className="relative overflow-x-auto rounded-[20px] border border-line bg-surface shadow-[var(--shadow)]">
          <table className="w-full min-w-[46rem] text-left text-sm">
            <thead className="border-b border-line text-muted">
              <tr>
                <th className="px-3 py-2 font-medium">Programme</th>
                <th className="px-3 py-2 font-medium">Requirement</th>
                <th className="px-3 py-2 font-medium">Value</th>
                <th className="px-3 py-2 font-medium">Status</th>
                <th className="px-3 py-2 font-medium">Source</th>
                <th className="px-3 py-2 font-medium">Last verified</th>
                <th className="px-3 py-2 font-medium">Why it is here</th>
                <th className="px-3 py-2"><span className="sr-only">Open</span></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {rows.map((r) => (
                <tr key={r.requirement_id} data-requirement={r.requirement_id}>
                  <td className="px-3 py-3 align-top">{r.programme_name}<br /><span className="text-xs text-muted">{r.university}</span></td>
                  <td className="px-3 py-3 align-top font-medium">{r.label}<br /><span className="text-xs font-normal text-muted">{r.pathway}</span></td>
                  <td className="px-3 py-3 align-top">{valueText(r.value) || <span className="text-muted">none</span>}</td>
                  <td className="px-3 py-3 align-top"><StatusBadge status={r.status} /></td>
                  <td className="px-3 py-3 align-top text-muted">{r.source.url.replace(/^https?:\/\//, "").split("/")[0]} · Tier {r.source.tier}</td>
                  <td className="px-3 py-3 align-top text-muted">{formatDate(r.verified_at ?? null)}</td>
                  <td className="px-3 py-3 align-top text-muted">{queueReason(r)}</td>
                  <td className="px-3 py-3 align-top"><Link href={`/admin/requirements/${r.requirement_id}`} className="font-medium text-primary hover:underline">Open</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
