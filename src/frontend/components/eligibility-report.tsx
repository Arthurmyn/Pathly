"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { fetchReport, findApplicationId, shortlist, summarySentence, type ReportView, type ResultRow } from "@/lib/eligibility-api";
import type { Outcome } from "@/lib/types";
import { useI18n } from "@/lib/i18n/store";
import { OutcomeBadge, StatusBadge } from "./badges";
import { IconChevron, IconLink } from "./icons";
import { Button, Callout, EmptyState, LinkButton } from "./ui";

const ORDER: Outcome[] = ["met", "not_met", "pending", "unknown"];

type Load =
  | { s: "loading" }
  | { s: "error"; message: string | null }
  | { s: "not_shortlisted" }
  | { s: "ready"; view: ReportView };

/** The applicant's eligibility for one programme, from the API: counts, then one row per requirement. */
export function EligibilityReport({ slug }: { slug: string }) {
  const auth = useAuth();
  const { m } = useI18n();
  const r = m.report;
  const token = auth.session?.token ?? null;
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<{ key: string; load: Load } | null>(null);
  const key = `${slug}#${attempt}#${token ?? ""}`;

  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    const done = (load: Load) => !controller.signal.aborted && setState({ key, load });
    (async () => {
      const id = await findApplicationId(slug, token, undefined, controller.signal);
      if (id == null) return done({ s: "not_shortlisted" });
      done({ s: "ready", view: await fetchReport(id, token, undefined, controller.signal) });
    })().catch((e: unknown) => done({ s: "error", message: e instanceof ApiError ? e.message : null }));
    return () => controller.abort();
  }, [slug, token, key]);

  const add = useCallback(async () => {
    if (!token) return;
    try {
      await shortlist(slug, token);
      setAttempt((n) => n + 1);
    } catch (e) {
      setState({ key, load: { s: "error", message: e instanceof ApiError ? e.message : r.addError } });
    }
  }, [slug, token, key, r.addError]);

  if (auth.status === "loading") return <p className="text-sm text-muted" role="status">{m.common.loading}</p>;
  if (!token) return <Callout>{r.signIn}</Callout>;
  const load: Load = state?.key === key ? state.load : { s: "loading" };

  if (load.s === "loading") return <p className="text-sm text-muted" role="status" aria-busy="true">{r.checking}</p>;
  if (load.s === "error") {
    return (
      <EmptyState title={r.loadError} action={<Button variant="secondary" onClick={() => setAttempt((n) => n + 1)}>{m.common.tryAgain}</Button>}>
        {load.message ?? r.loadError}
      </EmptyState>
    );
  }
  if (load.s === "not_shortlisted") {
    return (
      <EmptyState title={r.notShortlisted} action={<Button onClick={add}>{r.addShortlist}</Button>}>
        {r.addText}
      </EmptyState>
    );
  }
  return <ReportBody view={load.view} />;
}

/** Counts, the explanation of the counts and the rows. Separate from loading so it can be shown from data alone. */
export function ReportBody({ view }: { view: ReportView }) {
  const { counts } = view;
  const t = useI18n();
  const { m } = t;
  return (
    <div className="space-y-4">
      <section aria-label={m.report.summary} className="rounded-[20px] border border-line bg-surface p-4 shadow-[var(--shadow)]">
        <div className="flex h-2.5 w-full overflow-hidden rounded-full border border-line bg-surface-2" role="img" aria-label={ORDER.map((o) => `${counts[o]} ${m.outcome.label[o]}`).join(", ")}>
          {ORDER.map((o) => (counts[o] > 0 ? <span key={o} className={`bar-${o}`} style={{ width: `${(counts[o] / Math.max(counts.total, 1)) * 100}%` }} /> : null))}
        </div>
        <dl className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm">
          {ORDER.map((o) => (
            <div key={o} className="flex items-baseline gap-1.5" data-count={o}>
              <dd className="text-xl font-semibold tabular-nums">{counts[o]}</dd>
              <dt className="text-muted">{m.outcome.label[o]}</dt>
            </div>
          ))}
        </dl>
        <p className="mt-3 text-sm text-muted">
          {summarySentence(counts, t)} {t.f(m.report.checkedOn, { date: t.date(view.evaluatedOn) })}
        </p>
      </section>

      {!view.profileSaved ? (
        <Callout tone="warn" title={m.report.profileEmpty}>
          {m.report.profileEmptyText} <LinkButton href="/app/profile" variant="secondary">{m.report.editProfile}</LinkButton>
        </Callout>
      ) : null}

      {view.rows.length === 0 ? (
        <Callout>{m.report.counts.none}</Callout>
      ) : (
        <ul className="divide-y divide-line overflow-hidden rounded-[20px] border border-line bg-surface shadow-[var(--shadow)]">
          {view.rows.map((row) => (
            <Row key={row.id} row={row} />
          ))}
        </ul>
      )}
    </div>
  );
}

function Row({ row }: { row: ResultRow }) {
  const [open, setOpen] = useState(false);
  const { m, f, date } = useI18n();
  const q = m.requirement;
  const panel = `why-${row.id}`;
  const host = row.source.url.replace(/^https?:\/\//, "").split("/")[0];
  return (
    <li className="px-4 py-3" data-requirement={row.id} data-outcome={row.outcome}>
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
        <div className="min-w-0 flex-1">
          <p className="font-medium">{row.label}</p>
          <p className="mt-0.5 text-sm text-muted">
            {q.rule}: <span className="text-ink">{row.rule}</span> · {q.you} <span className="text-ink">{row.applicantValue}</span>
          </p>
          <p className="mt-1.5 inline-flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-muted">
            <a href={row.source.url} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1 text-primary underline-offset-2 hover:underline" title={row.source.title}>
              <IconLink size={12} />
              {host}
            </a>
            <span>{f(m.source.tier, { n: row.source.tier })}</span>
            <span>{row.verifiedAt ? f(m.source.verified, { date: date(row.verifiedAt) }) : m.source.notVerified}</span>
          </p>
        </div>
        <OutcomeBadge outcome={row.outcome} />
      </div>
      {row.unknownReason ? (
        <p className="mt-2 text-sm" style={{ color: "var(--oc-unknown-fg)" }} data-unknown-reason>
          {f(m.report.whyUnknown, { reason: row.unknownReason })}
        </p>
      ) : null}
      <button type="button" className="mt-2 inline-flex items-center gap-1 text-sm text-primary" aria-expanded={open} aria-controls={panel} onClick={() => setOpen((v) => !v)}>
        <IconChevron size={14} className={`transition-transform duration-200 ease-[var(--ease-out)] ${open ? "rotate-90" : ""}`} />
        {open ? q.hide : q.why}
      </button>
      {open ? (
        <div id={panel} className="slide-down mt-2 rounded-lg border border-line bg-bg p-3 text-sm">
          <dl className="grid gap-x-4 gap-y-1.5 sm:grid-cols-[9rem_1fr]">
            <dt className="text-muted">{q.rule}</dt>
            <dd>{row.rule}</dd>
            <dt className="text-muted">{q.yourValue}</dt>
            <dd>{row.applicantValue}</dd>
            <dt className="text-muted">{q.result}</dt>
            <dd>{row.explanation}</dd>
            <dt className="text-muted">{q.dataStatus}</dt>
            <dd>
              <StatusBadge status={row.dataStatus} /> <span className="text-muted">{m.status.help[row.dataStatus]}</span>
            </dd>
            <dt className="text-muted">{m.report.verification}</dt>
            <dd>{row.verificationText}</dd>
            <dt className="text-muted">{q.source}</dt>
            <dd>{f(q.sourceTier, { title: row.source.title, n: row.source.tier })}</dd>
            <dt className="text-muted">{q.validUntil}</dt>
            <dd>{date(row.validUntil)}</dd>
          </dl>
        </div>
      ) : null}
    </li>
  );
}
