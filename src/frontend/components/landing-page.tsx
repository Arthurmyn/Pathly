"use client";

import Link from "next/link";
import { StatusBadge } from "./badges";
import { IconArrowRight } from "./icons";
import { RouteStrip } from "./route-stations";
import { LinkButton } from "./ui";
import { useI18n } from "@/lib/i18n/store";
import type { DataStatus } from "@/lib/types";

const STATUSES: DataStatus[] = ["verified", "unverified", "stale", "missing", "conflict"];

/** The home page body; a client component so it follows the chosen language. */
export function LandingPage() {
  const { m } = useI18n();
  return (
    <div className="space-y-28">
      <section aria-labelledby="hero">
        <div className="enter pt-5">
          <h1 id="hero" className="text-balance text-[clamp(2.5rem,5.4vw,4.75rem)] font-medium leading-[1] tracking-[-0.035em] text-heading">
            {m.landing.title}
            <span className="block font-normal text-muted">{m.landing.titleRest}</span>
          </h1>
          <div className="mt-7 max-w-[40rem]">
            <p className="max-w-[34rem] text-[1.0625rem] leading-relaxed text-muted">
              {m.landing.lead}
            </p>
            <div className="mt-6 flex flex-wrap items-center gap-x-6 gap-y-3">
              <LinkButton href="/register">
                {m.landing.start} <IconArrowRight />
              </LinkButton>
              <Link href="/programs" className="press text-[15px] font-semibold text-ink underline decoration-strong decoration-2 underline-offset-[6px] transition-colors hover:decoration-primary">
                {m.landing.browse}
              </Link>
            </div>
          </div>
        </div>

      </section>

      <section aria-labelledby="route">
        <h2 id="route" className="max-w-[32rem] text-[clamp(1.7rem,3vw,2.4rem)] font-medium leading-[1.08] tracking-[-0.02em] text-heading">
          {m.landing.routeTitle}
        </h2>
        <div className="mt-12">
          <RouteStrip />
        </div>
      </section>

      <section aria-labelledby="trust" className="grid gap-x-16 gap-y-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
        <div>
          <h2 id="trust" className="text-[clamp(1.7rem,3vw,2.4rem)] font-medium leading-[1.08] tracking-[-0.02em] text-heading">
            {m.landing.trustTitle}
          </h2>
          <p className="mt-4 max-w-[28rem] text-[1.0625rem] leading-relaxed text-muted">
            {m.landing.trustText}
          </p>
          <div className="mt-6">
            <LinkButton href="/how-it-works" variant="secondary">
              {m.landing.howLink}
            </LinkButton>
          </div>
        </div>
        <dl className="divide-y divide-line border-y border-line">
          {STATUSES.map((s) => (
            <div key={s} className="grid grid-cols-[7.5rem_1fr] items-start gap-4 py-4">
              <dt>
                <StatusBadge status={s} />
                <span className="sr-only"> {m.status.label[s]}</span>
              </dt>
              <dd className="text-[15px] leading-snug text-muted">{m.status.help[s]}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section aria-labelledby="not" className="grid gap-x-16 gap-y-6 border-t-2 border-ink/80 pt-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
        <h2 id="not" className="text-[clamp(1.4rem,2.4vw,1.9rem)] font-medium leading-tight tracking-[-0.02em] text-heading">{m.landing.notTitle}</h2>
        <ul className="space-y-3 text-[1.0625rem] leading-relaxed text-muted">
          <li>{m.landing.not.submit}</li>
          <li>{m.landing.not.predict}</li>
          <li>{m.landing.not.guess}</li>
        </ul>
      </section>
    </div>
  );
}
