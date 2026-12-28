"use client";

import { useI18n } from "@/lib/i18n/store";
import type { Source } from "@/lib/types";
import { IconLink } from "./icons";

/** Source link with its tier and an absolute verification date. */
export function SourceChip({ source, date, dateLabel, plain = false }: { source: Source | null; date: string | null; /** a text with a `{date}` placeholder */ dateLabel?: string; plain?: boolean }) {
  const t = useI18n();
  const { m, f } = t;
  if (!source) {
    return <span className="text-xs text-muted">{m.source.none}</span>;
  }
  const host = source.url.replace(/^https?:\/\//, "").split("/")[0];
  return (
    <span className="inline-flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-muted">
      <a
        href={source.url}
        target="_blank"
        rel="noreferrer noopener"
        className="inline-flex items-center gap-1 text-primary underline-offset-2 hover:underline"
        title={source.title}
      >
        {plain ? null : <IconLink size={12} />}
        {host}
      </a>
      <span>{f(m.source.tier, { n: source.tier })}</span>
      {date ? <span>{f(dateLabel ?? m.source.verified, { date: t.date(date) })}</span> : <span>{m.source.notVerified}</span>}
      {source.retrievedAt ? <span>{f(m.source.retrieved, { date: t.date(source.retrievedAt) })}{source.snapshot ? m.source.archived : m.source.notArchived}</span> : null}
    </span>
  );
}
