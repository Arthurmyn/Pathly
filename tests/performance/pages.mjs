/**
 * Page load time in Chrome (DIP-73, NFR-06: pages within 2 seconds, 95th percentile).
 *
 *   PERF_SITE=https://stepup.website PERF_API=https://api.stepup.website npm run perf:pages
 *
 * Opens every public and applicant page 20 times, one at a time, each time as a new visitor with an
 * empty cache. A page is loaded when its content from the API is on the screen and nothing on it is
 * marked as loading; the time counts from the start of the navigation. The applicant pages use a
 * temporary account with an invented profile, deleted at the end.
 * PERF_LATENCY_MS adds a delay to every request, so a website on this computer can be compared with one
 * over a network; PERF_ONLY=/app,/programs measures only these pages; PERF_OUT names a file for the
 * results and PERF_COMMIT the measured version written into it.
 * Exits 1 when a page is over the limit or does not load.
 */
import { randomBytes } from "node:crypto";
import { writeFileSync } from "node:fs";
import { createRequire } from "node:module";

// Packages come from src/frontend/node_modules, where the script is run from.
const { chromium } = createRequire(process.cwd() + "/")("playwright-core");
const SITE = process.env.PERF_SITE ?? "http://localhost:3000";
const API = process.env.PERF_API ?? "http://localhost:8000";
const RUNS = Number(process.env.PERF_RUNS ?? 20);
const LATENCY_MS = Number(process.env.PERF_LATENCY_MS ?? 0);
const ONLY = process.env.PERF_ONLY?.split(",");
const LIMIT_MS = 2000;

const SLUGS = ["p06-new-york-university-courant-ms-computer-science", "p12-johns-hopkins-university-mse-computer-science", "p18-imperial-college-london-phd-computing-computing-research"];
const PROFILE = {
  current_degree: "bachelor", target_level: "master", field: "Computer Science", target_countries: ["United States"],
  gpa: { value: 3.4, scale: 4 }, language_tests: [{ test: "ielts", score: 6.5, planned: false, sections: null }],
  documents_ready: false, intake: "Fall 2027",
};

/** `ready`: what must be visible before the page counts as loaded. */
const PAGES = [
  { path: "/", ready: "h1" },
  { path: "/how-it-works", ready: "h1" },
  { path: "/programs", ready: 'main a[href^="/programs/"]' },
  { path: `/programs/${SLUGS[0]}`, ready: "[data-requirement]" },
  { path: "/institutions", ready: 'main a[href^="/institutions/"]' },
  { path: "/login", ready: "#email" },
  { path: "/register", ready: "#email" },
  { path: "/app", ready: 'main a[href^="/app/applications/"]', signedIn: true },
  { path: "/app/profile", ready: 'main input[type="number"]', signedIn: true },
  { path: "/app/onboarding", ready: 'ol[aria-label="Conversation"] > li', signedIn: true },
  { path: "/app/applications", ready: 'main a[href^="/app/applications/"]', signedIn: true },
  { path: `/app/applications/${SLUGS[0]}`, ready: "[data-requirement]", signedIn: true },
  { path: "/app/roadmap", ready: "[data-task]", signedIn: true },
  { path: "/app/advisor", ready: 'input[aria-label="Question"]', signedIn: true },
  { path: "/app/settings", ready: "h1", signedIn: true },
];

async function call(method, path, { token, body } = {}) {
  const response = await fetch(API + path, { method, headers: { "Content-Type": "application/json", ...(token && { Authorization: `Bearer ${token}` }) }, body: body && JSON.stringify(body) });
  if (!response.ok) throw new Error(`${method} ${path}: HTTP ${response.status}`);
  return response.status === 204 ? null : response.json();
}

/** Runs inside the page from its first moment; notes when the content is there. */
function watch(ready) {
  const visible = (e) => e.checkVisibility() && e.getClientRects().length > 0;
  const check = () => {
    const shown = [...document.querySelectorAll(ready)].some(visible);
    const loading = [...document.querySelectorAll('[aria-busy="true"]')].some(visible);
    if (shown && !loading) window.__loadedAt = performance.now();
    else requestAnimationFrame(check);
  };
  requestAnimationFrame(check);
}

/** The nearest-rank percentile: the value that `share` percent of the runs do not exceed. */
const percentile = (values, share) => [...values].sort((a, b) => a - b)[Math.max(0, Math.ceil((values.length * share) / 100) - 1)];

const email = `perf-${Date.now()}@example.com`;
const password = randomBytes(16).toString("hex");
const account = await call("POST", "/auth/register", { body: { email, password } });
const token = account.access_token;
const session = JSON.stringify({ token, expiresAt: Date.now() + account.expires_in * 1000, user: account.user });
const results = [];
let browser;
try {
  await call("PUT", "/profile", { token, body: PROFILE });
  const programmes = (await call("GET", "/programs?limit=200")).items;
  for (const slug of SLUGS) {
    const application = await call("POST", "/applications", { token, body: { programme_id: programmes.find((p) => p.slug === slug).id } });
    await call("GET", `/applications/${application.id}/roadmap`, { token });
  }

  browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, channel: process.env.CHROME_PATH ? undefined : "chrome" });
  for (const { path, ready, signedIn } of PAGES.filter((p) => !ONLY || ONLY.includes(p.path))) {
    const times = [], requests = [], slowest = [];
    let failure = null;
    for (let run = 0; run < RUNS && !failure; run++) {
      const context = await browser.newContext({ viewport: { width: 1360, height: 900 }, locale: "en-GB" });
      if (signedIn) await context.addInitScript(([key, value]) => sessionStorage.setItem(key, value), ["pathly-session-v1", session]);
      await context.addInitScript(watch, ready);
      const page = await context.newPage();
      if (LATENCY_MS) await (await context.newCDPSession(page)).send("Network.emulateNetworkConditions", { offline: false, latency: LATENCY_MS, downloadThroughput: -1, uploadThroughput: -1 });
      try {
        await page.goto(SITE + path, { waitUntil: "commit" });
        await page.waitForFunction(() => window.__loadedAt !== undefined, null, { timeout: 15_000 });
        const seen = await page.evaluate((api) => ({
          at: window.__loadedAt,
          api: performance.getEntriesByType("resource").filter((e) => e.name.startsWith(api) && e.responseEnd <= window.__loadedAt).map((e) => e.duration),
        }), API);
        times.push(seen.at);
        requests.push(seen.api.length);
        slowest.push(Math.max(0, ...seen.api));
      } catch (error) {
        failure = error.message.split("\n")[0];
      }
      await context.close();
    }
    const row = failure
      ? { path, failure }
      : { path, p50_ms: Math.round(percentile(times, 50)), p95_ms: Math.round(percentile(times, 95)), max_ms: Math.round(Math.max(...times)), api_requests: Math.max(...requests), slowest_api_p95_ms: Math.round(percentile(slowest, 95)) };
    results.push(row);
    console.log(failure ? `${path}: FAILED ${failure}` : `${path}: p50 ${row.p50_ms} ms, p95 ${row.p95_ms} ms, max ${row.max_ms} ms, ${row.api_requests} API requests, slowest ${row.slowest_api_p95_ms} ms`);
  }
} finally {
  await browser?.close();
  await call("DELETE", "/auth/me", { token, body: { password } });
}

if (process.env.PERF_OUT) writeFileSync(process.env.PERF_OUT, JSON.stringify({ measured_at: new Date().toISOString(), commit: process.env.PERF_COMMIT ?? null, site: SITE, added_latency_ms: LATENCY_MS, runs: RUNS, limit_ms: LIMIT_MS, results }, null, 2) + "\n");
const over = results.filter((r) => r.failure || r.p95_ms > LIMIT_MS);
console.log(over.length ? `\n${over.length} page(s) over ${LIMIT_MS} ms or not loaded: ${over.map((r) => r.path).join(", ")}` : `\nEvery page is within ${LIMIT_MS} ms (95th percentile of ${RUNS} loads).`);
process.exit(over.length ? 1 : 0);
