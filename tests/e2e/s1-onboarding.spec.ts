import { expect, register, savedProfile, say, test } from "./helpers";

// S1 (FR-01, FR-02, FR-03): sign in; describe background and goals in the chat; answer the
// follow-up questions; check and edit the extracted profile.
test("S1: a new applicant creates a profile in the chat", async ({ page }) => {
  await register(page, "s1");
  await page.goto("/app/onboarding");
  await expect(page.getByText("What is your current level of education").first()).toBeVisible();

  await test.step("the chat fills the proposal and asks for what is missing", async () => {
    const reply = await say(page, "Your message", "Send", "I have a bachelor in economics, GPA 3.4 of 4, and want a master in data science in Canada");
    await expect(reply).toContainText("IELTS or TOEFL");
    await expect(page.getByLabel("GPA", { exact: true })).toHaveValue("3.4");
    await expect(page.getByLabel("Field of study")).toHaveValue("Data Science");
  });

  await test.step("the follow-up answer completes the proposal", async () => {
    await say(page, "Your message", "Send", "IELTS 6.5, I want to start in Fall 2027");
    await expect(page.getByLabel("IELTS score")).toHaveValue("6.5");
    await expect(page.getByRole("progressbar", { name: "Needed for matching" })).toHaveAttribute("aria-valuenow", "100");
  });

  await test.step("nothing is in the profile before the applicant confirms", async () => {
    expect((await savedProfile(page)).gpa).toBeNull();
  });

  await test.step("the applicant corrects a value and confirms", async () => {
    await page.getByLabel("GPA", { exact: true }).fill("3.5");
    await page.getByLabel("GPA", { exact: true }).blur();
    await page.getByRole("button", { name: "Confirm profile" }).click();
    await expect(page.getByText("Profile saved to your account.")).toBeVisible();
  });

  await test.step("the profile page shows the confirmed values after a reload", async () => {
    await page.goto("/app/profile");
    await page.reload();
    await expect(page.getByRole("spinbutton", { name: /^GPA/ }).first()).toHaveValue("3.5");
    await expect(page.getByLabel("Field of study")).toHaveValue("Data Science");
  });
});
