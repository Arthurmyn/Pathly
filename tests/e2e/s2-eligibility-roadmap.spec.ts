import { expect, PROGRAMME, register, saveProfile, shortlist, test } from "./helpers";

// Chosen so that the programme's records give every outcome.
const PROFILE = {
  current_degree: "bachelor",
  target_level: "master",
  field: "Data Science",
  target_countries: ["United Kingdom"],
  gpa: { value: 2.9, scale: 4 },
  language_tests: [{ test: "ielts", score: null, planned: true, sections: null }],
  work_years: 5,
  work_field: "same",
  documents_ready: true,
  intake: "Fall 2027",
};

// S2 (FR-04, FR-05, FR-08, FR-09): choose a programme; read requirements with status, source and
// date; read the eligibility summary; get the roadmap and the reason for each task.
test("S2: an applicant checks eligibility and gets a roadmap", async ({ page }) => {
  await register(page, "s2");
  await saveProfile(page, PROFILE);

  await test.step("the programme page shows requirements with status, source and date", async () => {
    await shortlist(page);
    const gpa = page.locator("[data-requirement]").filter({ hasText: "[EC-R01]" });
    await expect(gpa).toHaveAttribute("data-status", "verified");
    await expect(gpa).toContainText("northfield.example");
    await expect(gpa).toContainText("20 Dec 2026");
  });

  const row = (id: string) => page.locator("[data-requirement]").filter({ hasText: `[${id}]` });

  await test.step("the eligibility summary counts the four outcomes", async () => {
    await page.goto(`/app/applications/${PROGRAMME.slug}`);
    for (const [outcome, count] of [["met", 1], ["not_met", 1], ["pending", 1], ["unknown", 3]]) {
      await expect(page.locator(`[data-count="${outcome}"]`).getByRole("definition")).toHaveText(String(count));
    }
    await expect(row("EC-R05")).toHaveAttribute("data-outcome", "met");
    await expect(row("EC-R01")).toHaveAttribute("data-outcome", "not_met");
    await expect(row("EC-R02")).toHaveAttribute("data-outcome", "pending");
  });

  await test.step("a record that is not Verified is Unknown, even when the applicant's value fits", async () => {
    await expect(row("EC-R09")).toHaveAttribute("data-outcome", "unknown"); // Conflict
    await expect(row("EC-R13")).toHaveAttribute("data-outcome", "unknown"); // Missing
    await expect(row("EC-R16")).toHaveAttribute("data-outcome", "unknown"); // Unverified; documents are ready
    await expect(row("EC-R16").locator("[data-unknown-reason]")).toBeVisible();
  });

  await test.step("the reason for an outcome opens", async () => {
    await row("EC-R01").getByRole("button", { name: "Why? Show the rule and source" }).click();
    await expect(row("EC-R01")).toContainText("Your GPA 2.9 is below the required 3.");
  });

  const task = (title: string) => page.locator("[data-task]").filter({ has: page.getByRole("checkbox", { name: title, exact: true }) });

  await test.step("the roadmap has a task with its reason for each gap", async () => {
    await page.getByRole("link", { name: "Open roadmap" }).click();
    await expect(page.getByRole("heading", { level: 2, name: PROGRAMME.name })).toBeVisible();
    await expect(page.getByText("Deadline 1 Mar 2027 · 0 of 15 tasks")).toBeVisible();
    await expect(task("Ask admissions whether other evidence can offset the GPA")).toContainText("Your GPA 2.9 is below the required 3.");
    await expect(task("Take IELTS (target 6.5 or more)")).toContainText("You plan to take the test");
    await expect(task("Verify with the university: [EC-R13] Work experience")).toContainText("No value is stored");
  });

  await test.step("dates count back from a Verified deadline and are not invented for another", async () => {
    await expect(task("Submit the application on the official website")).toContainText("26 Feb 2027");
    await expect(task("Write the motivation letter")).toContainText("Date after the deadline is verified");
  });

  await test.step("a finished task stays finished after a reload", async () => {
    await expect(task("Send the official IELTS score report").getByRole("checkbox")).toBeDisabled();
    await page.getByRole("checkbox", { name: "Take IELTS (target 6.5 or more)" }).click();
    await expect(task("Send the official IELTS score report").getByRole("checkbox")).toBeEnabled();
    await page.reload();
    await page.getByRole("button", { name: /^All tasks/ }).or(page.getByRole("tab", { name: /^All tasks/ })).click();
    await expect(page.getByRole("checkbox", { name: "Take IELTS (target 6.5 or more)" })).toBeChecked();
  });
});
