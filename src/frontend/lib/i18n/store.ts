"use client";

import { useSyncExternalStore } from "react";
import { DEFAULT_LOCALE, format, isLocale, localDate, plural, preferredLocale, type Locale, type Plural } from "./index";
import { MESSAGES, type Messages } from "./messages";

/**
 * The chosen language, kept in this browser (`localStorage`). The first visit takes the browser's
 * language when it is Russian or Kazakh. The server renders English; the page switches right
 * after it loads, so the first paint can be English for a moment.
 */
const KEY = "pathly.locale";
let current: Locale | null = null;
const listeners = new Set<() => void>();

function read(): Locale {
  if (current) return current;
  let stored: string | null = null;
  try {
    stored = window.localStorage.getItem(KEY);
  } catch {
    /* storage blocked: use the browser's language */
  }
  current = isLocale(stored) ? stored : preferredLocale(navigator.languages ?? [navigator.language]);
  document.documentElement.lang = current;
  return current;
}

export function setLocale(locale: Locale) {
  current = locale;
  try {
    window.localStorage.setItem(KEY, locale);
  } catch {
    /* the choice then lasts until the page is closed */
  }
  document.documentElement.lang = locale;
  listeners.forEach((l) => l());
}

export function useLocale(): Locale {
  return useSyncExternalStore(
    (cb) => {
      listeners.add(cb);
      return () => listeners.delete(cb);
    },
    read,
    () => DEFAULT_LOCALE,
  );
}

export interface I18n {
  locale: Locale;
  m: Messages;
  /** `{name}` placeholders filled in */
  f: (text: string, vars?: Record<string, string | number>) => string;
  /** the plural form for `n` */
  p: (n: number, forms: Plural) => string;
  /** an absolute date, or the "no date" text */
  date: (iso: string | null | undefined) => string;
}

const BUILT: Partial<Record<Locale, I18n>> = {};

/** One object per language, so it is stable between renders and safe in hook dependencies. */
export function i18nFor(locale: Locale): I18n {
  const m = MESSAGES[locale];
  return (BUILT[locale] ??= {
    locale,
    m,
    f: format,
    p: (n, forms) => plural(locale, n, forms),
    date: (iso) => (iso ? localDate(iso.slice(0, 10), locale) : m.common.noDate),
  });
}

/** The texts of the chosen language and its formatters. */
export function useI18n(): I18n {
  return i18nFor(useLocale());
}
