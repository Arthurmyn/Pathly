import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { fromApiProfile, toApiProfile, type ApiProfile } from "@/lib/profile-api";
import type { Profile } from "@/lib/types";
import { sampleProfile } from "./fixtures";

const NO_SECTIONS = { listening: null, reading: null, writing: null, speaking: null };
const NO_TEST = { score: null, planned: false, taken: false, sections: NO_SECTIONS };

const empty: Profile = {
  currentDegree: null,
  programme: null,
  field: null,
  targetField: null,
  targetLevel: null,
  targetCountries: [],
  gpa: null,
  gpaScale: 4,
  language: { ielts: NO_TEST, toefl: NO_TEST },
  exams: [],
  workYears: null,
  workField: null,
  workRole: null,
  funding: null,
  intake: null,
  budgetUsd: null,
  documentsReady: null,
};

const sample: Profile = { ...sampleProfile, field: "Информатика", workRole: "Backend developer" };

describe("toApiProfile", () => {
  it("sends exactly the fields of PUT /profile, which rejects unknown keys", () => {
    const schema = JSON.parse(readFileSync(path.join(__dirname, "../../src/frontend/lib/api/openapi.json"), "utf8"));
    const keys = Object.keys(schema.components.schemas.ProfileIn.properties).sort();
    expect(Object.keys(toApiProfile(sample)).sort()).toEqual(keys);
  });

  it("maps the target field, the GPA with its scale and the tests", () => {
    const api = toApiProfile({ ...sample, gpa: 85, gpaScale: 100 });
    expect(api.field).toBe("Искусственный интеллект");
    expect(api.gpa).toEqual({ value: 85, scale: 100 });
    expect(api.language_tests).toEqual([{ test: "toefl", score: 96, planned: false, sections: null }]);
    expect(api.exams).toEqual([{ name: "GRE", state: "planned" }]);
  });

  it("sends a planned test, IELTS sections with a score, and no test taken without a score", () => {
    const sections = { listening: 7, reading: 6.5, writing: 6, speaking: 6.5 };
    const p: Profile = {
      ...empty,
      language: { ielts: { score: 6.5, planned: false, taken: true, sections }, toefl: { ...NO_TEST, planned: true } },
    };
    expect(toApiProfile(p).language_tests).toEqual([
      { test: "ielts", score: 6.5, planned: false, sections },
      { test: "toefl", score: null, planned: true, sections: null },
    ]);
    const takenOnly: Profile = { ...empty, language: { ielts: { ...NO_TEST, taken: true }, toefl: NO_TEST } };
    expect(toApiProfile(takenOnly).language_tests).toEqual([]);
  });

  it("sends empty text as null and whole dollars", () => {
    const api = toApiProfile({ ...empty, targetField: "   ", budgetUsd: 15000.4 });
    expect(api.field).toBeNull();
    expect(api.budget_usd).toBe(15000);
  });
});

describe("fromApiProfile", () => {
  it("gives back what was sent, keeping the browser-only fields", () => {
    expect(fromApiProfile(toApiProfile(sample), sample)).toEqual(sample);
    const withScore: Profile = { ...sample, exams: [{ name: "GRE", state: "passed", score: 320 }] };
    expect(fromApiProfile(toApiProfile(withScore), withScore)).toEqual(withScore);
  });

  it("reads the API's values over the browser's copy", () => {
    const api: ApiProfile = {
      current_degree: "bachelor",
      target_level: "master",
      field: "Data Science",
      target_countries: ["Germany"],
      gpa: { value: 4.5, scale: 5 },
      language_tests: [{ test: "ielts", score: 7, planned: true, sections: { listening: 7, reading: 7, writing: 6.5, speaking: 7.5 } }],
      exams: [{ name: "gre", state: "passed" }],
      intake: "Fall 2027",
      budget_usd: 20000,
    };
    const p = fromApiProfile(api, { ...sample, exams: [{ name: "GRE", state: "passed", score: 320 }] });
    expect(p.targetField).toBe("Data Science");
    expect(p.field).toBe(sample.field); // the speciality of the current degree is browser-only
    expect(p.programme).toBe(sample.programme);
    expect(p.workRole).toBe("Backend developer");
    expect(p.gpa).toBe(4.5);
    expect(p.gpaScale).toBe(5);
    expect(p.language.ielts).toEqual({ score: 7, planned: true, taken: true, sections: { listening: 7, reading: 7, writing: 6.5, speaking: 7.5 } });
    expect(p.language.toefl).toEqual(NO_TEST);
    expect(p.exams).toEqual([{ name: "gre", state: "passed", score: 320 }]);
    expect(p.workYears).toBeNull();
    expect(p.documentsReady).toBeNull();
  });

  it("keeps a test marked taken without a score, which the API cannot store", () => {
    const base: Profile = { ...empty, language: { ielts: { ...NO_TEST, taken: true }, toefl: NO_TEST } };
    expect(fromApiProfile(toApiProfile(base), base).language.ielts.taken).toBe(true);
  });

  it("fills an empty profile from an empty answer", () => {
    expect(fromApiProfile({}, empty)).toEqual(empty);
  });
});
