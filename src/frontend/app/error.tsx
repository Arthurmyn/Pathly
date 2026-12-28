"use client";

import Link from "next/link";
import { useEffect } from "react";
import { useI18n } from "@/lib/i18n/store";

/** Shown when a page throws while rendering. The shell is gone, so it offers the two ways out. */
export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  const { m, f } = useI18n();
  const e = m.errors;
  useEffect(() => {
    console.error(error);
  }, [error]);
  return (
    <main id="content" className="mx-auto flex min-h-screen max-w-xl flex-col items-start justify-center gap-4 px-6 py-12">
      <h1 className="text-2xl font-semibold">{e.title}</h1>
      <p className="text-muted" role="alert">
        {e.text}
        {error.digest ? ` ${f(e.reference, { digest: error.digest })}` : ""}
      </p>
      <div className="flex flex-wrap gap-3">
        <button type="button" onClick={reset} className="press inline-flex min-h-10 items-center rounded-full bg-primary px-5 py-2 text-sm font-semibold text-primary-fg">
          {m.common.tryAgain}
        </button>
        <Link href="/" className="press inline-flex min-h-10 items-center rounded-full border border-line bg-surface px-5 py-2 text-sm font-semibold">
          {e.start}
        </Link>
      </div>
    </main>
  );
}
