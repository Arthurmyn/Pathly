"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { formatDate } from "@/lib/dates";
import { fetchReport, findApplicationId, shortlist, summarySentence, type ReportView, type ResultRow } from "@/lib/eligibility-api";
import { STATUS_HELP } from "@/lib/status";
import type { Outcome } from "@/lib/types";
import { useI18n } from "@/lib/i18n/store";
import { OutcomeBadge, StatusBadge } from "./badges";
import { IconChevron, IconLink } from "./icons";
import { Button, Callout, EmptyState, LinkButton } from "./ui";

const ORDER: Outcome[] = ["met", "not_met", "pending", "unknown"];

type Load =
  | { s: "loading" }
  | { s: "error"; message: string }
  | { s: "not_shortlisted" }
  | { s: "ready"; view: ReportView };

/** The applicant's eligibility for one programme, from the API: counts, then one row per requirement. */
export function EligibilityReport({ slug }: { slug: string }) {
  const auth = useAuth();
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
    })().catch((e: unknown) => done({ s: "error", message: e instanceof ApiError ? e.message : "The eligibility report could not be loaded." }));
    return () => controller.abort();
  }, [slug, token, key]);

  const add = useCallback(async () => {
    if (!token) return;
    try {
      await shortlist(slug, token);
      setAttempt((n) => n + 1);
    } catch (e) {
      setState({ key, load: { s: "error", message: e instanceof ApiError ? e.message : "The programme could not be added." } });
    }
  }, [slug, token, key]);

  if (auth.status === "loading") return <p className="text-sm text-muted" role="status">Loading…</p>;
  if (!token) return <Callout>Sign in to see your eligibility for this programme.</Callout>;
  const load: Load = state?.key === key ? state.load : { s: "loading" };

  if (load.s === "loading") return <p className="text-sm text-muted" role="status" aria-busy="true">Checking your eligibility…</p>;
  if (load.s === "error") {
    return (
      <EmptyState title="The eligibility report could not be loaded" action={<Button variant="secondary" onClick={() => setAttempt((n) => n + 1)}>Try again</Button>}>
        {load.message}
      </EmptyState>
    );
  }
  if (load.s === "not_shortlisted") {
    return (
      <EmptyState title="This programme is not in your shortlist" action={<Button onClick={add}>Add to my shortlist</Button>}>
        Add it to see Met, Not met, Pending or Unknown for every requirement.
      </EmptyState>
    );
  }
  return <ReportBody view={load.view} />;
}

/** Counts, the explanation of the counts and the rows. Separate from loading so it can be shown from data alone. */
export function ReportBody({ view }: { view: ReportView }) {
  const { counts } = view;
  const { m } = useI18n();
  return (
    <div className="space-y-4">
      <section aria-label="Summary" className="rounded-[20px] border border-line bg-surface p-4 shadow-[var(--shadow)]">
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
          {summarySentence(counts)} Checked on {formatDate(view.evaluatedOn)}.
        </p>
      </section>

      {!view.profileSaved ? (
        <Callout tone="warn" title="Your profile is empty">
          Requirements that depend on your background are Unknown until you save your profile. <LinkButton href="/app/profile" variant="secondary">Edit my profile</LinkButton>
        </Callout>
      ) : null}

      {view.rows.length === 0 ? (
        <Callout>No requirements are stored for this programme yet.</Callout>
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
  const panel = `why-${row.id}`;
  const host = row.source.url.replace(/^https?:\/\//, "").split("/")[0];
  return (
    <li className="px-4 py-3" data-requirement={row.id} data-outcome={row.outcome}>
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
        <div className="min-w-0 flex-1">
          <p className="font-medium">{row.label}</p>
          <p className="mt-0.5 text-sm text-muted">
            Rule: <span className="text-ink">{row.rule}</span> · You: <span className="text-ink">{row.applicantValue}</span>
          </p>
          <p className="mt-1.5 inline-flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-muted">
            <a href={row.source.url} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1 text-primary underline-offset-2 hover:underline" title={row.source.title}>
              <IconLink size={12} />
              {host}
            </a>
            <span>Tier {row.source.tier}</span>
            <span>{row.verifiedAt ? `Verified ${formatDate(row.verifiedAt)}` : "not verified"}</span>
          </p>
        </div>
        <OutcomeBadge outcome={row.outcome} />
      </div>
      {row.unknownReason ? (
        <p className="mt-2 text-sm" style={{ color: "var(--oc-unknown-fg)" }} data-unknown-reason>
          Why Unknown: {row.unknownReason}
        </p>
      ) : null}
      <button type="button" className="mt-2 inline-flex items-center gap-1 text-sm text-primary" aria-expanded={open} aria-controls={panel} onClick={() => setOpen((v) => !v)}>
        <IconChevron size={14} className={`transition-transform duration-200 ease-[var(--ease-out)] ${open ? "rotate-90" : ""}`} />
        {open ? "Hide details" : "Why? Show the rule and source"}
      </button>
      {open ? (
        <div id={panel} className="slide-down mt-2 rounded-lg border border-line bg-bg p-3 text-sm">
          <dl className="grid gap-x-4 gap-y-1.5 sm:grid-cols-[9rem_1fr]">
            <dt className="text-muted">Rule</dt>
            <dd>{row.rule}</dd>
            <dt className="text-muted">Your value</dt>
            <dd>{row.applicantValue}</dd>
            <dt className="text-muted">Result</dt>
            <dd>{row.explanation}</dd>
            <dt className="text-muted">Data status</dt>
            <dd>
              <StatusBadge status={row.dataStatus} /> <span className="text-muted">{STATUS_HELP[row.dataStatus]}</span>
            </dd>
            <dt className="text-muted">Verification</dt>
            <dd>{row.verificationText}</dd>
            <dt className="text-muted">Source</dt>
            <dd>{row.source.title} (Tier {row.source.tier})</dd>
            <dt className="text-muted">Valid until</dt>
            <dd>{formatDate(row.validUntil)}</dd>
          </dl>
        </div>
      ) : null}
    </li>
  );
}
