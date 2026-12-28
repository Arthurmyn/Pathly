"use client";

import Link from "next/link";
import { useEffect } from "react";

/** Shown when a page throws while rendering. The shell is gone, so it offers the two ways out. */
export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);
  return (
    <main id="content" className="mx-auto flex min-h-screen max-w-xl flex-col items-start justify-center gap-4 px-6 py-12">
      <h1 className="text-2xl font-semibold">Something went wrong</h1>
      <p className="text-muted" role="alert">
        This page could not be shown. Your data is safe. Try again, or go back to the start page.
        {error.digest ? ` Reference: ${error.digest}.` : ""}
      </p>
      <div className="flex flex-wrap gap-3">
        <button type="button" onClick={reset} className="press inline-flex min-h-10 items-center rounded-full bg-primary px-5 py-2 text-sm font-semibold text-primary-fg">
          Try again
        </button>
        <Link href="/" className="press inline-flex min-h-10 items-center rounded-full border border-line bg-surface px-5 py-2 text-sm font-semibold">
          Start page
        </Link>
      </div>
    </main>
  );
}
