import { describe, expect, it } from "vitest";
import { ApiError, NETWORK_ERROR } from "@/lib/api/client";
import { listText, missingFrom, profileErrorText } from "@/lib/profile-messages";

const SAVE = "save your profile";

describe("profileErrorText", () => {
  it("names the invalid fields of a 422 without echoing values", () => {
    const error = new ApiError(422, "validation_error", "Validation failed", null, null, [
      { loc: ["body", "gpa"], msg: "Value error, value must not be above the scale", type: "value_error" },
      { loc: ["body", "work_years"], msg: "Value error, work_years has at most one decimal place", type: "value_error" },
    ]);
    expect(profileErrorText(error, SAVE)).toBe(
      "Please correct: GPA: value must not be above the scale; Years of work: work_years has at most one decimal place.",
    );
  });

  it("lists the required fields a confirmation lacks", () => {
    const error = new ApiError(422, "validation_error", "Required fields are missing", null, null, { message: "…", missing: ["gpa", "intake"] });
    expect(missingFrom(error)).toEqual(["gpa", "intake"]);
    expect(profileErrorText(error, "confirm your profile")).toBe("Still needed before you confirm: GPA and Intake.");
  });

  it("explains a lost connection, an ended session and a server failure", () => {
    expect(profileErrorText(new ApiError(0, NETWORK_ERROR, "x"), SAVE)).toMatch(/^Cannot reach Pathly, so we could not save your profile/);
    expect(profileErrorText(new ApiError(401, "unauthorized", "Not authenticated"), SAVE)).toMatch(/Log in again/);
    expect(profileErrorText(new ApiError(503, "unavailable", "x"), SAVE)).toBe("Pathly could not save your profile right now. Try again in a few minutes.");
    expect(profileErrorText(new Error("bug"), SAVE)).toMatch(/Reload the page/);
  });

  it("keeps the API's own words for a rate limit", () => {
    const error = new ApiError(429, "rate_limited", "Too many extractions this hour; fill in the form or try later", null, 30);
    expect(profileErrorText(error, SAVE)).toBe("Too many extractions this hour; fill in the form or try later. Try again in 30 seconds.");
  });
});

describe("listText", () => {
  it("joins with commas and a final and", () => {
    expect(listText([])).toBe("");
    expect(listText(["A"])).toBe("A");
    expect(listText(["A", "B", "C"])).toBe("A, B and C");
  });
});
