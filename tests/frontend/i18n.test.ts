import { describe, expect, it } from "vitest";
import { format, localDate, LOCALES, plural, preferredLocale } from "@/lib/i18n";
import { MESSAGES } from "@/lib/i18n/messages";

type Tree = { [key: string]: Tree | string };

/** Every text of a dictionary by its path; plural forms are joined under their path. */
function texts(tree: Tree, prefix = ""): Map<string, string[]> {
  const out = new Map<string, string[]>();
  for (const [key, value] of Object.entries(tree)) {
    const path = prefix ? `${prefix}.${key}` : key;
    if (typeof value === "string") out.set(path, [value]);
    else if ("other" in value && typeof value.other === "string") out.set(path, Object.values(value) as string[]);
    else for (const [p, v] of texts(value, path)) out.set(p, v);
  }
  return out;
}

const placeholders = (values: string[]) => new Set(values.flatMap((v) => [...v.matchAll(/\{(\w+)\}/g)].map((m) => m[1])));

describe("dictionaries", () => {
  const english = texts(MESSAGES.en as unknown as Tree);

  it("has texts", () => {
    expect(english.size).toBeGreaterThan(10);
  });

  for (const locale of LOCALES) {
    const other = texts(MESSAGES[locale] as unknown as Tree);

    it(`${locale} has exactly the English keys`, () => {
      expect([...other.keys()].sort()).toEqual([...english.keys()].sort());
    });

    it(`${locale} has no empty text`, () => {
      const empty = [...other].filter(([, v]) => v.some((x) => !x.trim())).map(([k]) => k);
      expect(empty).toEqual([]);
    });

    it(`${locale} uses the same placeholders as English`, () => {
      const wrong = [...english].filter(([k, v]) => {
        const mine = placeholders(other.get(k) ?? []);
        const source = placeholders(v);
        return mine.size !== source.size || [...source].some((p) => !mine.has(p));
      });
      expect(wrong.map(([k]) => k)).toEqual([]);
    });
  }

  it("Russian and Kazakh are translated, not copied from English", () => {
    for (const locale of ["ru", "kk"] as const) {
      const other = texts(MESSAGES[locale] as unknown as Tree);
      const same = [...english].filter(([k, v]) => v.join() === other.get(k)?.join() && /[a-z]{4,}/i.test(v.join()));
      // Allowed to stay the same: names and codes such as "IELTS" or "GPA".
      expect(same.map(([k]) => k).filter((k) => !ALLOWED_SAME.has(k))).toEqual([]);
    }
  });
});

/** Texts that are the same in every language (product names, test names, codes). */
const ALLOWED_SAME = new Set<string>([]);

describe("format and plural", () => {
  it("fills placeholders and keeps unknown ones", () => {
    expect(format("{a} of {b}", { a: 1, b: 2 })).toBe("1 of 2");
    expect(format("{a} {x}", { a: 1 })).toBe("1 {x}");
  });

  it("chooses Russian plural forms", () => {
    const forms = MESSAGES.ru.status.records;
    expect([1, 2, 5, 21, 11].map((n) => plural("ru", n, forms))).toEqual(["1 запись", "2 записи", "5 записей", "21 запись", "11 записей"]);
    expect(plural("en", 1, MESSAGES.en.status.records)).toBe("1 record");
    expect(plural("en", 3, MESSAGES.en.status.records)).toBe("3 records");
  });
});

describe("preferredLocale and localDate", () => {
  it("takes the first supported browser language", () => {
    expect(preferredLocale(["de-DE", "ru-RU", "en"])).toBe("ru");
    expect(preferredLocale(["kk-KZ"])).toBe("kk");
    expect(preferredLocale(["kz"])).toBe("kk");
    expect(preferredLocale(["fr"])).toBe("en");
  });

  it("writes absolute dates in each language", () => {
    expect(localDate("2026-09-12", "en")).toBe("12 Sep 2026");
    expect(localDate("2026-09-12", "ru")).toBe("12 сент. 2026");
    expect(localDate("2026-09-12", "kk")).toBe("12 қыр. 2026 ж.");
  });
});
