import { expect, PROGRAMME, register, say, shortlist, test } from "./helpers";

// S3 (FR-10, NFR-03): ask about a requirement; read the answer and its source; ask a question
// without a verified source and receive a refusal.
test("S3: an applicant asks the advisor", async ({ page }) => {
  await register(page, "s3");
  await shortlist(page);
  await page.goto("/app/advisor");
  await expect(page.getByText(`Ask about a requirement of ${PROGRAMME.name}.`)).toBeVisible();
  const ask = (question: string) => say(page, "Question", "Ask", question);

  await test.step("an answer cites its source with the verification date", async () => {
    const answer = await ask("What IELTS score do I need?");
    await expect(answer).toContainText("IELTS at least 6.5, no section below 6 [1]");
    const source = answer.getByRole("list", { name: "Sources" }).getByRole("listitem");
    await expect(source).toHaveCount(1);
    await expect(source).toContainText("20 Dec 2026");
    await expect(source.getByRole("link").first()).toHaveAttribute("href", "https://www.northfield.example/study/msc-data-science");
  });

  await test.step("a question without a verified source is refused", async () => {
    const refusal = await ask("What work experience is required?");
    await expect(refusal.locator('[data-refusal="no_verified_sources"]')).toContainText("No verified source");
    await expect(refusal.getByRole("link", { name: "Open the official page" })).toBeVisible();
    await expect(refusal.getByRole("list", { name: "Sources" })).toHaveCount(0);
  });

  await test.step("a record with conflicting sources is named and not used as a fact", async () => {
    const refusal = await ask("What TOEFL score do I need?");
    await expect(refusal.locator('[data-refusal="record_conflict"]')).toContainText("[EC-R09] TOEFL iBT 92");
  });
});

// DIP-76: on a laptop window the conversation was a strip of about 125 px, and all eight people of
// the walkthroughs could not read the answer.
test("S3: the answer can be read in a small laptop window", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 620 });
  await register(page, "s3-small");
  await shortlist(page);
  await page.goto("/app/advisor");
  const answer = await say(page, "Question", "Ask", "What IELTS score do I need?");
  await expect(answer).toContainText("IELTS at least 6.5, no section below 6 [1]");
  const conversation = page.getByRole("region", { name: "Conversation" });
  expect((await conversation.boundingBox())!.height).toBeGreaterThanOrEqual(250);
  await expect(answer).toBeInViewport();
  await expect(answer.getByRole("list", { name: "Sources" })).toBeVisible();
});
