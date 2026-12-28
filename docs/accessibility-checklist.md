# Accessibility and states checklist (DIP-66)

How to run the automated check, and the list a person goes through before a release. Target: WCAG 2.1 level AA.

## Automated check

```bash
cd src/frontend
npm ci
npx next build
npm run a11y
```

It needs Google Chrome (or set `CHROME_PATH`). It starts the built app and opens every route (`tests/a11y/routes.mjs`) at 320, 375, 768 and 1280 px wide, with the API replaced by a mock that answers in four conditions:

| Condition | What the page gets |
|---|---|
| ready | Data (a programme, an application, a plan, ...) |
| empty | Empty lists, an empty profile |
| error | HTTP 500 on every API call |
| loading | The call never answers |

For each of the 27 routes × 4 conditions × 4 widths it fails on:

- any axe-core violation of WCAG 2.0/2.1 A and AA, including colour contrast, labels, ARIA and landmarks (animations are switched off so colours are measured at rest);
- sideways scrolling of the page (reflow at 320 px, no horizontal scroll at the other widths);
- a blank page, a page without a `main` landmark, or without exactly one `h1`;
- keyboard use on the pages that have the application frame: the skip link is the first Tab stop, shows focus and moves focus to the main content; on a phone the menu opens by keyboard with focus inside it, Escape closes it and focus returns to the menu button.

`tests/frontend/contrast.test.ts` (part of `npx vitest run`) checks the colour tokens in `globals.css` against 4.5:1 text contrast, so a token change fails before the browser run.

The audit exercises the API-backed pages with mocked answers; it does not need the backend. It does not replace the manual list below.

## Manual checklist

Tick an item only after doing it on the build you are releasing. Record the date and who checked at the bottom.

### States (every page)

- [ ] Loading: slow the network in the browser tools; each page shows a loading message, never a blank page, and no content jumps when data arrives.
- [ ] Empty: with a new account, each list page (programmes, applications, roadmap, checklist, admin lists) says what is missing and what to do next.
- [ ] Error: stop the backend; each page shows what failed and a "Try again" button, and the button works once the backend is back.
- [ ] A wrong address shows the "Page not found" page; a crashing page shows "Something went wrong" with a way out.

### Layout

- [ ] Phone (375 px): no sideways scrolling, tap targets are at least 40 px, tables scroll inside their own box.
- [ ] Tablet (768 px) and desktop (1280 px, 1920 px): content is not stretched or cut off; the sidebar collapses and expands.
- [ ] Zoom the browser to 200 % and 400 %: text is not cut off, nothing overlaps.
- [ ] Landscape phone: the menu and dialogs can still be reached and closed.

### Keyboard

- [ ] Tab order follows the visual order on every page; nothing is skipped and there is no keyboard trap.
- [ ] Focus is always visible (blue outline, also on dark buttons).
- [ ] Menus, selects, comboboxes and tabs work with Arrow keys, Enter, Space and Escape; Escape returns focus to where it was.
- [ ] After a form or a status change succeeds or fails, the message is announced (`role="status"` or `role="alert"`) and focus is not lost.

### Screen reader (VoiceOver or NVDA)

- [ ] Each page has one h1 and headings in order; landmarks (navigation, main) are announced.
- [ ] Every input has a label that is read; error and help text is read with it.
- [ ] Status and outcome badges are read as text (Verified, Unknown, Not met), not as colour only.
- [ ] Icon-only buttons have a name; decorative icons are hidden.

### Colour and motion

- [ ] Status and outcome are never shown by colour alone (each also has a label, and a different shape).
- [ ] With "reduce motion" switched on in the system settings, entrance and tick animations are off.
- [ ] Text stays readable with a forced high-contrast or dark colour setting of the browser.

## Result of the last run

| Check | Result |
|---|---|
| Automated browser audit (`npm run a11y`) | Passed, see the pull request of DIP-66 for the run |
| Contrast tokens (`tests/frontend/contrast.test.ts`) | Passed |
| Manual checklist | Not done yet: the boxes above are for a person to tick; record the name and date here |

Checked by: ______  Date: ______  Build: ______
