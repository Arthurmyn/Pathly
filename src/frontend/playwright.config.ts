import path from "node:path";
import { defineConfig } from "@playwright/test";

/**
 * End-to-end tests of scenarios S1 to S3 (DIP-71): the built website, the API and PostgreSQL. The
 * tests live in the repository-level tests/ folder; how to run them is in tests/e2e/README.md.
 */
const API_PORT = process.env.E2E_API_PORT ?? "8177";
const WEB_PORT = process.env.E2E_WEB_PORT ?? "3177";
const api = `http://localhost:${API_PORT}`;
const web = `http://localhost:${WEB_PORT}`;
const root = path.resolve(__dirname, "../..");

export default defineConfig({
  testDir: path.join(root, "tests/e2e"),
  tsconfig: path.join(root, "tests/e2e/tsconfig.json"),
  outputDir: path.join(__dirname, "test-results"),
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: 0, // a test that passes only sometimes must be seen, not repeated
  reporter: "list",
  use: {
    baseURL: web,
    // Google Chrome of the computer, like the accessibility audit; nothing to download.
    channel: "chrome",
    locale: "en-GB",
    timezoneId: "UTC",
    viewport: { width: 1360, height: 1000 },
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  webServer: [
    {
      command: `"${process.env.E2E_PYTHON ?? "python3"}" server.py`,
      cwd: path.join(root, "tests/e2e"),
      url: `${api}/health/db`,
      env: { E2E_API_PORT: API_PORT, FRONTEND_ORIGIN: web },
      timeout: 60_000,
    },
    {
      // The API address is fixed in the website when it is built.
      command: `npm run build && npm start -- -p ${WEB_PORT}`,
      cwd: __dirname,
      url: web,
      env: { NEXT_PUBLIC_API_URL: api },
      timeout: 240_000,
    },
  ],
});
