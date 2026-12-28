import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Page not found" };

export default function NotFound() {
  return (
    <main id="content" className="mx-auto flex min-h-screen max-w-xl flex-col items-start justify-center gap-4 px-6 py-12">
      <h1 className="text-2xl font-semibold">Page not found</h1>
      <p className="text-muted">No page has this address. It may have moved, or the link may be wrong.</p>
      <div className="flex flex-wrap gap-3">
        <Link href="/" className="press inline-flex min-h-10 items-center rounded-full bg-primary px-5 py-2 text-sm font-semibold text-primary-fg">Start page</Link>
        <Link href="/programs" className="press inline-flex min-h-10 items-center rounded-full border border-line bg-surface px-5 py-2 text-sm font-semibold">Browse programmes</Link>
      </div>
    </main>
  );
}
