"use client";

import { useI18n } from "@/lib/i18n/store";
import type { DataStatus, Outcome } from "@/lib/types";
import { OutcomeBadge, StatusBadge } from "./badges";
import { Card, LinkButton } from "./ui";

const STATUSES: DataStatus[] = ["verified", "unverified", "stale", "missing", "conflict"];

const OUTCOMES: Outcome[] = ["met", "not_met", "pending", "unknown"];

/** The "How it works" page body, in the chosen language. */
export function HowItWorksPage() {
  const { m, f } = useI18n();
  const t = m.how;
  return (
    <article className="mx-auto max-w-3xl space-y-12">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight">{t.title}</h1>
        <p className="mt-3 text-lg text-muted">
          {t.lead}
        </p>
      </header>

      <section aria-labelledby="statuses" className="space-y-4">
        <h2 id="statuses" className="text-xl font-semibold">{t.statusesTitle}</h2>
        <p className="text-muted">{t.statusesLead}</p>
        <div tabIndex={0} role="region" aria-label={t.tableRegion} className="relative overflow-x-auto rounded-[20px] border border-line bg-surface shadow-[var(--shadow)]">
          <table className="w-full min-w-[34rem] text-left text-sm">
            <thead className="border-b border-line text-muted">
              <tr>
                <th className="px-4 py-2 font-medium">{t.colStatus}</th>
                <th className="px-4 py-2 font-medium">{t.colMeaning}</th>
                <th className="px-4 py-2 font-medium">{t.colMatching}</th>
                <th className="px-4 py-2 font-medium">{t.colAdvisor}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {STATUSES.map((s) => (
                <tr key={s}>
                  <td className="px-4 py-3 align-top"><StatusBadge status={s} /></td>
                  <td className="px-4 py-3 align-top text-muted">{m.status.help[s]}</td>
                  <td className="px-4 py-3 align-top">{t.effect[s].matching}</td>
                  <td className="px-4 py-3 align-top">{t.effect[s].advisor}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section aria-labelledby="tiers" className="space-y-3">
        <h2 id="tiers" className="text-xl font-semibold">{t.tiersTitle}</h2>
        <ul className="space-y-2 text-muted">
          <li><strong className="text-ink">{f(t.tier, { n: 1 })}</strong>: {t.tier1}</li>
          <li><strong className="text-ink">{f(t.tier, { n: 2 })}</strong>: {t.tier2}</li>
          <li><strong className="text-ink">{f(t.tier, { n: 3 })}</strong>: {t.tier3}</li>
        </ul>
      </section>

      <section aria-labelledby="freshness" className="space-y-3">
        <h2 id="freshness" className="text-xl font-semibold">{t.staleTitle}</h2>
        <p className="text-muted">
          {t.staleText}
        </p>
        <Card>
          <p className="text-sm">
            {t.staleTry}
          </p>
        </Card>
      </section>

      <section aria-labelledby="outcomes" className="space-y-4">
        <h2 id="outcomes" className="text-xl font-semibold">{t.outcomesTitle}</h2>
        <p className="text-muted">{t.outcomesLead}</p>
        <ul className="space-y-2">
          {OUTCOMES.map((o) => (
            <li key={o} className="flex items-start gap-3 rounded-lg border border-line bg-surface px-4 py-3">
              <span className="w-28 shrink-0"><OutcomeBadge outcome={o} /></span>
              <span className="text-sm text-muted">{t.outcome[o]}</span>
            </li>
          ))}
        </ul>
        <p className="text-sm text-muted">{t.noVerdict}</p>
      </section>

      <div className="flex flex-wrap gap-3">
        <LinkButton href="/programs">{t.browse}</LinkButton>
        <LinkButton href="/register" variant="secondary">{t.build}</LinkButton>
      </div>
    </article>
  );
}
