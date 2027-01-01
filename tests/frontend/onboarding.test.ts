import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { ApiError, NETWORK_ERROR } from "@/lib/api/client";
import { extractionFailure, extractionReply, keepEdits, missingRequired, openingMessage, REQUIRED_FIELDS, valueText, type Draft } from "@/lib/onboarding";
import type { ApiProfile } from "@/lib/profile-api";

const COMPLETE: ApiProfile = {
  current_degree: "bachelor",
  target_level: "master",
  field: "Data Science",
  target_countries: ["Germany", "Netherlands"],
  gpa: { value: 3.6, scale: 4 },
  language_tests: [{ test: "ielts", score: 6.5, planned: false, sections: null }],
  intake: "Fall 2027",
};

function draft(proposal: ApiProfile, extra: Partial<Draft> = {}): Draft {
  return { id: 1, status: "open", proposal, missing: missingRequired(proposal), questions: [], rejected: [], ready_to_confirm: missingRequired(proposal).length === 0, ...extra };
}

describe("required fields", () => {
  it("are the backend's REQUIRED_FIELDS, in the same order", () => {
    const source = readFileSync(path.join(__dirname, "../../src/backend/app/domain/onboarding.py"), "utf8");
    const block = source.match(/REQUIRED_FIELDS: Tuple\[str, \.\.\.\] = \(([^)]*)\)/);
    expect(block).not.toBeNull();
    const backend = [...block![1].matchAll(/"([a-z_]+)"/g)].map((m) => m[1]);
    expect([...REQUIRED_FIELDS]).toEqual(backend);
  });

  it("counts empty lists and text as missing", () => {
    expect(missingRequired(COMPLETE)).toEqual([]);
    expect(missingRequired({ ...COMPLETE, target_countries: [], field: "", gpa: null })).toEqual(["field", "target_countries", "gpa"]);
    expect(missingRequired({})).toEqual([...REQUIRED_FIELDS]);
  });
});

describe("keepEdits", () => {
  it("keeps an edit unless the new message changed that field", () => {
    const before: ApiProfile = { gpa: { value: 3.6, scale: 4 }, intake: "Fall 2027" };
    const after: ApiProfile = { gpa: { value: 3.6, scale: 4 }, intake: "Spring 2028" };
    const edits: Partial<ApiProfile> = { gpa: { value: 3.7, scale: 4 }, intake: "Fall 2028" };
    expect(keepEdits(before, after, edits)).toEqual({ gpa: { value: 3.7, scale: 4 } });
  });

  it("treats a missing value and null alike", () => {
    expect(keepEdits({}, { budget_usd: null }, { budget_usd: 20000 })).toEqual({ budget_usd: 20000 });
  });
});

describe("valueText", () => {
  it("writes every kind of value briefly", () => {
    const p: ApiProfile = {
      ...COMPLETE,
      language_tests: [
        { test: "ielts", score: 6.5, planned: true },
        { test: "toefl", score: null, planned: true },
      ],
      exams: [{ name: "GRE", state: "planned" }],
      work_years: 1,
      work_field: "related",
      funding: "scholarship",
      documents_ready: false,
      budget_usd: 30000,
    };
    expect(valueText("current_degree", p)).toBe("Bachelor's degree");
    expect(valueText("target_level", p)).toBe("Master's");
    expect(valueText("target_countries", p)).toBe("Germany, Netherlands");
    expect(valueText("gpa", p)).toBe("3.6 / 4");
    expect(valueText("language_tests", p)).toBe("IELTS 6.5 (retake planned), TOEFL planned");
    expect(valueText("exams", p)).toBe("GRE planned");
    expect(valueText("work_years", p)).toBe("1 year");
    expect(valueText("work_field", p)).toBe("related field");
    expect(valueText("funding", p)).toBe("Scholarship");
    expect(valueText("documents_ready", p)).toBe("Not ready");
    expect(valueText("budget_usd", p)).toBe("$30,000");
    expect(valueText("intake", {})).toBeNull();
  });
});

describe("extractionReply", () => {
  it("says what was added, what was refused and asks the next questions", () => {
    const after = draft(
      { ...COMPLETE, gpa: null, intake: null },
      {
        rejected: [{ field: "gpa", value: 5.2, reason: "value must not be above the scale" }],
        questions: [
          { field: "gpa", question: "What is your GPA, and on which scale?" },
          { field: "intake", question: "When do you want to start?" },
        ],
      },
    );
    const before: ApiProfile = { target_level: "master" };
    expect(extractionReply(before, after)).toBe(
      "I added to your profile: Current degree: Bachelor's degree; Field of study: Data Science; Target countries: Germany, Netherlands; Language test: IELTS 6.5. " +
        "I could not use GPA (value must not be above the scale). What is your GPA, and on which scale? When do you want to start?",
    );
  });

  it("says when nothing new was found, and when the profile is ready", () => {
    expect(extractionReply(COMPLETE, draft(COMPLETE))).toBe(
      "I could not find new profile details in that message. Everything needed for matching is there. Check the profile on the right, correct anything that is wrong, and confirm it.",
    );
  });

  it("opens with the draft's questions", () => {
    const start = draft({}, { status: "not_started", id: null, questions: [{ field: "current_degree", question: "What is your current level of education?" }] });
    expect(openingMessage(start)).toMatch(/What is your current level of education\?$/);
  });
});

describe("extractionFailure", () => {
  const llm = (status: number, code: string) => new ApiError(status, code, "from the API");

  it("offers manual entry when the language model fails or is not configured", () => {
    for (const [status, code] of [
      [502, "invalid_output"],
      [502, "refused"],
      [503, "unavailable"],
      [503, "timeout"],
      [503, "configuration"],
      [502, "internal"],
    ] as const) {
      const failure = extractionFailure(llm(status, code));
      expect(failure.manual).toBe(true);
      expect(failure.text).toMatch(/by hand/);
      expect(failure.text).not.toContain("from the API"); // a configuration detail is never shown
    }
  });

  it("explains the hourly limit", () => {
    expect(extractionFailure(llm(429, "rate_limited"))).toEqual({
      text: "You have reached the limit of AI messages for this hour. Fill in your profile by hand, or try again later.",
      manual: true,
    });
  });

  it("does not send the applicant to the form when the database is down", () => {
    const failure = extractionFailure(llm(503, "database_unavailable"));
    expect(failure.manual).toBe(false);
    expect(failure.text).not.toMatch(/by hand/);
  });

  it("does not blame the model for a lost connection or an ended session", () => {
    expect(extractionFailure(new ApiError(0, NETWORK_ERROR, "x")).manual).toBe(false);
    expect(extractionFailure(llm(401, "unauthorized"))).toEqual({ text: "Your session has ended. Log in again to continue.", manual: false });
  });
});
