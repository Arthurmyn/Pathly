/**
 * Interface languages (DIP-67): English, Russian and Kazakh.
 *
 * Every text of the interface lives in one dictionary per language (`messages/`). English is the
 * source: the other two must have exactly its shape, so a missing text is a type error. A text may
 * hold `{name}` placeholders (`format`) and a count may choose between plural forms (`plural`).
 * Data from the API (programme names, requirement labels, sources, advisor answers) is not
 * translated: it is shown as the official source states it.
 */
export const LOCALES = ["en", "ru", "kk"] as const;
export type Locale = (typeof LOCALES)[number];
export const DEFAULT_LOCALE: Locale = "en";

/** The name of each language in that language, for the switcher. */
export const LOCALE_NAMES: Record<Locale, string> = { en: "English", ru: "Русский", kk: "Қазақша" };
/** Short codes shown in the switcher. Kazakhstan's own short form is KZ. */
export const LOCALE_SHORT: Record<Locale, string> = { en: "EN", ru: "RU", kk: "KZ" };

export function isLocale(value: unknown): value is Locale {
  return typeof value === "string" && (LOCALES as readonly string[]).includes(value);
}

/** The first supported language of the browser's list, else English. */
export function preferredLocale(languages: readonly string[]): Locale {
  for (const tag of languages) {
    const base = tag.toLowerCase().split("-")[0];
    if (base === "kz") return "kk";
    if (isLocale(base)) return base;
  }
  return DEFAULT_LOCALE;
}

/** `{name}` in the text replaced by `vars.name`; an unknown placeholder stays as it is. */
export function format(text: string, vars: Record<string, string | number> = {}): string {
  return text.replace(/\{(\w+)\}/g, (whole, name: string) => (name in vars ? String(vars[name]) : whole));
}

/** Plural forms of one text. Russian uses one, few and many; English and Kazakh one and other. */
export interface Plural {
  one: string;
  few?: string;
  many?: string;
  other: string;
}

const RULES: Partial<Record<Locale, Intl.PluralRules>> = {};

/** The form for `n`, with `{n}` filled in. */
export function plural(locale: Locale, n: number, forms: Plural): string {
  const rules = (RULES[locale] ??= new Intl.PluralRules(locale));
  const category = rules.select(n) as keyof Plural;
  const text = forms[category] ?? forms.other;
  return format(text, { n });
}

const MONTHS: Record<Locale, string[]> = {
  en: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
  ru: ["янв.", "февр.", "мар.", "апр.", "мая", "июн.", "июл.", "авг.", "сент.", "окт.", "нояб.", "дек."],
  kk: ["қаң.", "ақп.", "нау.", "сәу.", "мам.", "мау.", "шіл.", "там.", "қыр.", "қаз.", "қар.", "жел."],
};

/** An absolute date in the language: "12 Sep 2026", "12 сент. 2026", "12 қыр. 2026 ж.". */
export function localDate(iso: string, locale: Locale): string {
  const [y, m, d] = iso.split("-").map(Number);
  const month = MONTHS[locale][m - 1];
  return locale === "kk" ? `${d} ${month} ${y} ж.` : `${d} ${month} ${y}`;
}
