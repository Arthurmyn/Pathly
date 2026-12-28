"use client";

import { useI18n } from "@/lib/i18n/store";

/** The privacy page body, in the chosen language. */
export function PrivacyNotice() {
  const { m } = useI18n();
  const t = m.privacy;
  const sections: [string, string][] = [
    [t.storedTitle, t.stored],
    [t.aiTitle, t.ai],
    [t.deleteTitle, t.delete],
    [t.demoTitle, `${t.demo} ${t.language}`],
  ];
  return (
    <article className="mx-auto max-w-3xl space-y-6">
      <h1 className="text-3xl font-semibold tracking-tight">{t.title}</h1>
      <p className="text-muted">{t.lead}</p>
      {sections.map(([title, text]) => (
        <section key={title} className="space-y-2">
          <h2 className="text-xl font-semibold">{title}</h2>
          <p className="text-muted">{text}</p>
        </section>
      ))}
    </article>
  );
}
