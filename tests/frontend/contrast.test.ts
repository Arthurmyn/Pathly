import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

/** WCAG 2.1 contrast of the colour tokens in globals.css (DIP-66). The browser audit checks real pages; this catches a token change at once. */
const css = readFileSync(join(__dirname, "../../src/frontend/app/globals.css"), "utf8");

function token(name: string): string {
  const match = css.match(new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{6})`));
  if (!match) throw new Error(`token --${name} is not a plain hex colour`);
  return match[1];
}

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

const SURFACES = ["page", "sheet", "surface", "bg", "neutral-bg"];

describe("colour contrast of text tokens (WCAG AA, 4.5:1)", () => {
  for (const text of ["text", "heading", "muted", "primary", "success", "info", "warning", "danger", "neutral"]) {
    for (const surface of SURFACES) {
      it(`${text} on ${surface}`, () => {
        expect(contrast(token(text), token(surface))).toBeGreaterThanOrEqual(4.5);
      });
    }
  }

  it("white text on the primary button, also on hover", () => {
    expect(contrast(token("primary-fg"), token("primary"))).toBeGreaterThanOrEqual(4.5);
    expect(contrast(token("primary-fg"), token("primary-hover"))).toBeGreaterThanOrEqual(4.5);
  });

  for (const [fg, bg] of [["success", "success-bg"], ["info", "info-bg"], ["warning", "warning-bg"], ["danger", "danger-bg"], ["primary", "primary-soft"]]) {
    it(`${fg} on its tinted background ${bg}`, () => {
      expect(contrast(token(fg), token(bg))).toBeGreaterThanOrEqual(4.5);
    });
  }

  it("the focus ring is visible against the page (3:1)", () => {
    expect(contrast(token("focus"), token("page"))).toBeGreaterThanOrEqual(3);
  });
});
