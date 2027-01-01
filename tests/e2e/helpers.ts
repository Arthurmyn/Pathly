import { readFileSync } from "node:fs";
import path from "node:path";
import { expect, test as base, type Page } from "@playwright/test";

const dataset = JSON.parse(readFileSync(path.join(__dirname, "../../evaluation/datasets/edge-cases.json"), "utf8"));

/** Synthetic programme of DIP-57 with Verified, Conflict, Missing and Unverified records. */
export const PROGRAMME = { slug: "eval-northfield-msc-data-science", name: "MSc Data Science (synthetic)" };

/** The browser shows the same day the API uses, and an error inside the page fails the test. */
export const test = base.extend({
  page: async ({ page }, use) => {
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(error.message));
    await page.clock.setFixedTime(new Date(`${dataset.evaluationDay}T12:00:00Z`));
    await use(page);
    expect(errors, "errors inside the page").toEqual([]);
  },
});

export { expect };

/** Creates a new applicant through the sign-up page. */
export async function register(page: Page, scenario: string) {
  await page.goto("/register");
  await page.getByLabel("Email").fill(`${scenario}-${crypto.randomUUID()}@example.com`);
  await page.getByLabel("Password", { exact: true }).fill("e2e-password-ok");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.waitForURL("**/app/profile");
}

/** Adds the programme to the shortlist from its public page. */
export async function shortlist(page: Page) {
  await page.goto(`/programs/${PROGRAMME.slug}`);
  await expect(page.getByRole("heading", { level: 1, name: PROGRAMME.name })).toBeVisible();
  await page.getByRole("button", { name: "Add to shortlist" }).click();
  await expect(page.getByRole("button", { name: "Remove from shortlist" })).toBeVisible();
}

/** Sends a chat message and returns the assistant's next reply. */
export async function say(page: Page, field: string, button: string, text: string) {
  const replies = page.getByRole("list", { name: "Conversation" }).getByRole("listitem").filter({ hasText: /Pathly( · |$)/ });
  const before = await replies.count();
  await page.getByLabel(field, { exact: true }).fill(text);
  await page.getByRole("button", { name: button, exact: true }).click();
  await expect(replies).toHaveCount(before + 1);
  return replies.last();
}

/** Calls the API as the applicant who is signed in on the page. */
async function callApi(page: Page, method: "GET" | "PUT", path: string, data?: object) {
  const token = await page.evaluate(() => JSON.parse(sessionStorage.getItem("pathly-session-v1")!).token as string);
  const api = `http://localhost:${process.env.E2E_API_PORT ?? "8177"}`;
  const response = await page.request.fetch(api + path, { method, data, headers: { Authorization: `Bearer ${token}` } });
  expect(response.ok(), `${method} ${path}`).toBe(true);
  return response.json();
}

export const savedProfile = (page: Page) => callApi(page, "GET", "/profile");

/** A shortcut for scenarios that start with a complete profile; S1 tests entering one. */
export const saveProfile = (page: Page, profile: object) => callApi(page, "PUT", "/profile", profile);
