"use client";

import { useI18n } from "@/lib/i18n/store";
import type { Messages } from "@/lib/i18n/messages";
import { PageHeader } from "./ui";

/** The heading of a server-rendered page, in the chosen language. */
export function PageIntro({ page }: { page: keyof Messages["pages"] }) {
  const { m } = useI18n();
  return <PageHeader title={m.pages[page].title} subtitle={m.pages[page].subtitle} />;
}

export function PageLoading({ page }: { page: "programmes" }) {
  const { m } = useI18n();
  return <p className="text-sm text-muted" aria-busy="true">{m.pages[page].loading}</p>;
}
