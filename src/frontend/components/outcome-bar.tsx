"use client";

import type { Summary } from "@/lib/eligibility";
import { useI18n } from "@/lib/i18n/store";
import type { Outcome } from "@/lib/types";

const ORDER: Outcome[] = ["met", "not_met", "pending", "unknown"];

/** Segmented bar of result counts. Shows counts, never a percentage or a "match score". */
export function OutcomeBar({ summary }: { summary: Pick<Summary, Outcome | "total"> }) {
  const { m } = useI18n();
  return (
    <div>
      <div className="bar-reveal flex h-2.5 w-full overflow-hidden rounded-full border border-line bg-surface-2" role="img" aria-label={ORDER.map((o) => `${summary[o]} ${m.outcome.label[o]}`).join(", ")}>
        {ORDER.map((o) =>
          summary[o] > 0 ? (
            <span key={o} className={`bar-${o}`} style={{ width: `${(summary[o] / Math.max(summary.total, 1)) * 100}%` }} />
          ) : null,
        )}
      </div>
      <dl className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm">
        {ORDER.map((o) => (
          <div key={o} className="flex items-baseline gap-1.5">
            <dd className="text-xl font-semibold tabular-nums">{summary[o]}</dd>
            <dt className="text-muted">{m.outcome.label[o]}</dt>
          </div>
        ))}
      </dl>
    </div>
  );
}
