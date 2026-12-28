"use client";

import { useI18n } from "@/lib/i18n/store";
import { effectiveStatus } from "@/lib/status";
import type { Deadline } from "@/lib/types";
import { StatusBadge } from "./badges";
import { SourceChip } from "./source-chip";

/** The deadline with its status, source and date. A deadline that is not Verified is never shown as a plain date. */
export function DeadlineLine({ deadline, today }: { deadline: Deadline; today: string }) {
  const { m, f, date } = useI18n();
  const status = effectiveStatus(deadline, today);
  const usable = status === "verified" && deadline.date;
  return (
    <div className="flex flex-wrap items-start justify-between gap-2">
      <div>
        <p className="text-sm text-muted">{deadline.label}</p>
        <p className="text-lg font-semibold">{usable ? date(deadline.date) : m.source.noVerifiedDeadline}</p>
        {deadline.note ? <p className="max-w-xl text-sm">{deadline.note}</p> : null}
        {status === "conflict" ? <p className="text-sm" style={{ color: "var(--st-conflict-fg)" }}>{deadline.conflictNote}</p> : null}
        {status === "stale" ? <p className="text-sm" style={{ color: "var(--st-stale-fg)" }}>{f(m.source.expired, { date: date(deadline.validUntil) })}</p> : null}
        <div className="mt-1"><SourceChip source={deadline.source} date={deadline.verifiedAt} /></div>
      </div>
      <StatusBadge status={status} quiet />
    </div>
  );
}
