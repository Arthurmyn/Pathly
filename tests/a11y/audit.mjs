/**
 * Automated accessibility and layout audit (DIP-66).
 *
 *   npm run build && npm run a11y            (from src/frontend)
 *
 * Starts the built app, opens every route in Chrome at a phone and a desktop width, with the API
 * answered by a mock in four conditions (ready, empty, error, loading), and checks:
 *  - axe-core (WCAG 2.1 A and AA, including colour contrast) has no violation;
 *  - the page has no horizontal scroll;
 *  - a state is shown: never a blank page.
 * Needs Google Chrome (or set CHROME_PATH). Exits 1 on any failure.
 */
import { spawn } from "node:child_process";
import { createRequire } from "node:module";
import { setTimeout as sleep } from "node:timers/promises";
import { FIXTURES, ROUTES } from "./routes.mjs";

// Packages come from src/frontend/node_modules, where the script is run from.
const require = createRequire(process.cwd() + "/");
const { chromium } = require("playwright-core");
const axeSource = (await import("node:fs")).readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const PORT = process.env.A11Y_PORT || "3107";
const BASE = `http://localhost:${PORT}`;
const API = "http://localhost:8000";
const SIZES = [
  { name: "narrow", width: 320, height: 640 }, // WCAG 1.4.10 reflow: no sideways scrolling at 320 px
  { name: "phone", width: 375, height: 740 },
  { name: "tablet", width: 768, height: 1024 },
  { name: "desktop", width: 1280, height: 800 },
];
const CONDITIONS = (process.env.A11Y_CONDITIONS || "ready,empty,error,loading").split(",");

const server = spawn("npx", ["next", "start", "-p", PORT], { stdio: "ignore", env: { ...process.env, NEXT_PUBLIC_API_URL: API } });
const stop = () => server.kill();
process.on("exit", stop);

async function waitForServer() {
  for (let i = 0; i < 60; i++) {
    try { if ((await fetch(BASE)).ok) return; } catch { /* not up yet */ }
    await sleep(500);
  }
  throw new Error("The app did not start; run `npm run build` first.");
}

function sessionFor(role) {
  return JSON.stringify({ token: "t.t.t", expiresAt: Date.now() + 3_600_000, user: { id: 1, email: role === "admin" ? "admin@example.com" : "applicant@example.com", role } });
}

/** Answers every API call for one condition. */
function mock(condition, role) {
  return async (route) => {
    const url = new URL(route.request().url());
    const key = `${route.request().method()} ${url.pathname}`;
    if (url.pathname === "/auth/me") return route.fulfill({ json: { id: 1, email: role === "admin" ? "admin@example.com" : "applicant@example.com", role: role === "admin" ? "administrator" : "applicant" } });
    if (condition === "loading") return new Promise(() => {});
    if (condition === "error") return route.fulfill({ status: 500, json: { code: "internal_error", message: "Something went wrong on the server.", request_id: "r", detail: null } });
    const fixture = FIXTURES(condition === "ready")[key] ?? FIXTURES(condition === "ready")[url.pathname];
    if (fixture !== undefined) return route.fulfill({ json: fixture });
    return route.fulfill({ status: 404, json: { code: "not_found", message: "Not found", request_id: "r", detail: null } });
  };
}

const failures = [];
let checked = 0;


/** Keyboard use: the skip link is the first stop and works, focus is visible, and the phone menu opens and closes by keyboard. */
async function keyboard(page, label, size) {
  if ((await page.locator(".skip-link").count()) === 0) return; // pages without the application frame
  await page.keyboard.press("Tab");
  const first = await page.evaluate(() => ({ skip: document.activeElement?.classList.contains("skip-link"), outline: getComputedStyle(document.activeElement).outlineStyle }));
  if (!first.skip) failures.push(`${label}: the first Tab stop is not the skip link`);
  else if (first.outline === "none") failures.push(`${label}: the skip link shows no focus`);
  await page.keyboard.press("Enter");
  if (!(await page.evaluate(() => document.activeElement?.id === "content"))) failures.push(`${label}: the skip link does not move focus to the main content`);
  if (size.name !== "phone") return;
  const menu = page.getByRole("button", { name: "Open menu" });
  await menu.focus();
  await page.keyboard.press("Enter");
  await page.waitForTimeout(150);
  const inside = await page.evaluate(() => !!document.activeElement?.closest("[role=dialog][aria-label=Menu]"));
  if (!inside) failures.push(`${label}: opening the menu does not move focus into it`);
  await page.keyboard.press("Escape");
  await page.waitForTimeout(400);
  if ((await page.locator("[role=dialog][aria-label=Menu]").count()) !== 0) failures.push(`${label}: Escape does not close the menu`);
  else if (!(await page.evaluate(() => document.activeElement?.getAttribute("aria-label") === "Open menu"))) failures.push(`${label}: closing the menu does not return focus to its button`);
}

async function audit({ route, condition, size }) {
  // Reduced motion: entrance animations are over at once, so colours are measured at rest.
  const context = await browser.newContext({ viewport: { width: size.width, height: size.height }, reducedMotion: "reduce" });
  if (route.role) await context.addInitScript(([k, v]) => sessionStorage.setItem(k, v), ["pathly-session-v1", sessionFor(route.role)]);
  await context.route(`${API}/**`, mock(condition, route.role));
  const page = await context.newPage();
  const label = `${route.path} [${condition}, ${size.name}]`;
  try {
    await page.goto(BASE + route.path, { waitUntil: "load" });
    await page.waitForTimeout(700);
    await page.addScriptTag({ content: axeSource });
    const result = await page.evaluate(async () => {
      const axeResult = await window.axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"] } });
      const doc = document.documentElement;
      return {
        violations: axeResult.violations.map((v) => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.slice(0, 3).map((n) => n.target.join(" ") + " :: " + (n.failureSummary || "").split("\n").slice(1, 3).join(" ")) })),
        overflow: doc.scrollWidth - doc.clientWidth,
        text: document.body.innerText.trim().length,
        main: !!document.querySelector("main, [role=main]"),
        h1: document.querySelectorAll("h1").length,
      };
    });
    checked++;
    for (const v of result.violations) failures.push(`${label}: axe ${v.id} (${v.impact}) ${v.help}\n      ${v.nodes.join("\n      ")}`);
    if (result.overflow > 1) failures.push(`${label}: horizontal scroll, ${result.overflow}px wider than the screen`);
    if (result.text < 20) failures.push(`${label}: blank page`);
    if (!result.main) failures.push(`${label}: no main landmark`);
    if (result.h1 !== 1) failures.push(`${label}: ${result.h1} h1 headings, expected 1`);
    if (condition === "ready") await keyboard(page, label, size);
  } catch (error) {
    failures.push(`${label}: ${error.message.split("\n")[0]}`);
  } finally {
    await context.close();
  }
}

await waitForServer();
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, channel: process.env.CHROME_PATH ? undefined : "chrome" });
try {
  const jobs = [];
  for (const route of ROUTES) {
    for (const condition of CONDITIONS) {
      if (condition === "ready" && route.noReady) continue;
      for (const size of SIZES) jobs.push({ route, condition, size });
    }
  }
  // A few pages at a time keeps the run short.
  const WORKERS = Number(process.env.A11Y_WORKERS || 4);
  let next = 0;
  await Promise.all(Array.from({ length: WORKERS }, async () => {
    while (next < jobs.length) await audit(jobs[next++]);
  }));
} finally {
  await browser.close();
  stop();
}

console.log(`${checked} page states checked.`);
if (failures.length) {
  console.log(`\n${failures.length} problem(s):\n` + failures.map((f) => " - " + f).join("\n"));
  process.exit(1);
}
console.log("No accessibility or layout problems found.");
