"use client";

import { LOCALE_NAMES, LOCALE_SHORT, LOCALES } from "@/lib/i18n";
import { setLocale, useI18n } from "@/lib/i18n/store";

/** EN · RU · KZ: switches the interface language at once and remembers it in this browser. */
export function LanguageSwitcher() {
  const { locale, m } = useI18n();
  return (
    <div role="group" aria-label={m.language.choose} className="flex items-center rounded-full bg-surface-2 p-0.5 text-xs font-semibold">
      {LOCALES.map((l) => (
        <button
          key={l}
          type="button"
          lang={l}
          aria-pressed={l === locale}
          title={LOCALE_NAMES[l]}
          onClick={() => setLocale(l)}
          className={`rounded-full px-2.5 py-1 transition-colors duration-150 ${l === locale ? "bg-surface text-ink shadow-[var(--shadow)]" : "text-muted hover:text-ink"}`}
        >
          {/* The visible code starts the accessible name (WCAG 2.5.3); the full name follows for screen readers. */}
          {LOCALE_SHORT[l]}<span className="sr-only"> {LOCALE_NAMES[l]}</span>
        </button>
      ))}
    </div>
  );
}
