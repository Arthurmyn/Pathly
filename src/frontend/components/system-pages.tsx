"use client";

import Link from "next/link";
import { useI18n } from "@/lib/i18n/store";

/** Body of the 404 page, in the chosen language (the page itself stays a server component for its metadata). */
export function NotFoundBody() {
  const { m } = useI18n();
  const e = m.errors;
  return (
    <main id="content" className="mx-auto flex min-h-screen max-w-xl flex-col items-start justify-center gap-4 px-6 py-12">
      <h1 className="text-2xl font-semibold">{e.notFound}</h1>
      <p className="text-muted">{e.notFoundText}</p>
      <div className="flex flex-wrap gap-3">
        <Link href="/" className="press inline-flex min-h-10 items-center rounded-full bg-primary px-5 py-2 text-sm font-semibold text-primary-fg">{e.start}</Link>
        <Link href="/programs" className="press inline-flex min-h-10 items-center rounded-full border border-line bg-surface px-5 py-2 text-sm font-semibold">{e.browse}</Link>
      </div>
    </main>
  );
}

/** "Loading…" in the chosen language, for the route loading state. */
export function LoadingText() {
  const { m } = useI18n();
  return <p className="text-sm text-muted">{m.common.loading}</p>;
}
