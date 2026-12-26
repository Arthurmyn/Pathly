"use client";

import { useState } from "react";
import { allCountries } from "@/lib/countries";
import { intakeOptions } from "@/lib/intake";
import { valueText } from "@/lib/onboarding";
import type { ApiProfile } from "@/lib/profile-api";
import { GPA_SCALES } from "@/lib/profile-fields";
import { MultiSelect, NumberField, Pills, SelectField, TextField } from "./form-controls";

const COUNTRIES = allCountries();
const DEGREES = [
  { value: "high_school", label: "High school" },
  { value: "bachelor", label: "Bachelor's degree" },
  { value: "master", label: "Master's degree" },
];
const TARGETS = [
  { value: "bachelor", label: "Bachelor's" },
  { value: "master", label: "Master's" },
  { value: "phd", label: "Doctoral / PhD" },
];
const SCALES = GPA_SCALES.map((s) => ({ value: String(s), label: `Out of ${s}` }));
const WORK = [
  { value: "same", label: "Same field" },
  { value: "related", label: "Related field" },
  { value: "other", label: "Other field" },
];
type Test = "ielts" | "toefl";
const TEST_RANGE: { [t in Test]: { max: number; step: number } } = { ielts: { max: 9, step: 0.5 }, toefl: { max: 120, step: 1 } };

const NEEDED = "Needed before you confirm.";

/**
 * The profile the onboarding chat proposes, as the API stores it, for the applicant to check and
 * correct before confirming (S1). Required fields that are still empty say so.
 */
export function ProposalEditor({ value, missing, today, onChange }: { value: ApiProfile; missing: string[]; today: string; onChange: (patch: Partial<ApiProfile>) => void }) {
  const [scale, setScale] = useState<number>(value.gpa?.scale ?? 4);
  const gpaScale = value.gpa?.scale ?? scale;
  const help = (field: string, text?: string) => (missing.includes(field) ? NEEDED : text);
  const intakes = intakeOptions(today);
  if (value.intake && !intakes.includes(value.intake)) intakes.unshift(value.intake);

  function changeScale(v: string | null) {
    const next = Number(v ?? 4);
    setScale(next);
    // A GPA above the new scale cannot be on it; ask for it again rather than convert it.
    if (value.gpa) onChange({ gpa: value.gpa.value <= next ? { value: value.gpa.value, scale: next } : null });
  }

  function test(t: Test) {
    return (value.language_tests ?? []).find((x) => x.test === t);
  }
  function setTest(t: Test, patch: { score?: number | null; planned?: boolean }) {
    const before = test(t);
    const score = patch.score !== undefined ? patch.score : before?.score ?? null;
    const planned = patch.planned ?? before?.planned ?? false;
    const others = (value.language_tests ?? []).filter((x) => x.test !== t);
    // A test needs a score or a plan; one with neither is left out.
    const entry = score == null && !planned ? [] : [{ test: t, score, planned, sections: score != null ? before?.sections ?? null : null }];
    onChange({ language_tests: [...others, ...entry].sort((a, b) => a.test.localeCompare(b.test)) });
  }

  return (
    <div className="space-y-4">
      <div className="grid gap-4">
        <SelectField label="Current degree" value={value.current_degree ?? null} options={DEGREES} help={help("current_degree")} onChange={(v) => onChange({ current_degree: v as ApiProfile["current_degree"] })} />
        <SelectField label="Target degree" value={value.target_level ?? null} options={TARGETS} help={help("target_level")} onChange={(v) => onChange({ target_level: v as ApiProfile["target_level"] })} />
        <TextField label="Field of study" value={value.field ?? null} placeholder="What you want to study next" help={help("field")} onChange={(v) => onChange({ field: v })} />
        <div className="text-sm font-medium">
          <span>Target countries</span>
          <MultiSelect label="Target countries" placeholder="Choose countries" value={value.target_countries ?? []} options={COUNTRIES} onChange={(v) => onChange({ target_countries: v })} />
          {missing.includes("target_countries") ? <span className="mt-1 block text-xs font-normal text-muted">{NEEDED}</span> : null}
        </div>
        <div className="grid grid-cols-2 gap-3">
          <NumberField label="GPA" value={value.gpa?.value ?? null} min={0} max={gpaScale} step={gpaScale <= 5 ? 0.01 : 0.1} help={help("gpa")} onCommit={(v) => onChange({ gpa: v == null ? null : { value: v, scale: gpaScale } })} />
          <SelectField label="GPA scale" value={String(gpaScale)} options={SCALES} onChange={changeScale} />
        </div>
        <fieldset>
          <legend className="text-sm font-medium">Language test</legend>
          {missing.includes("language_tests") ? <p className="text-xs text-muted">{NEEDED} Give a score or tick that you plan to take a test.</p> : null}
          <div className="mt-1 grid grid-cols-2 gap-3">
            {(["ielts", "toefl"] as const).map((t) => (
              <div key={t}>
                <NumberField compact label={`${t.toUpperCase()} score`} value={test(t)?.score ?? null} min={0} max={TEST_RANGE[t].max} step={TEST_RANGE[t].step} onCommit={(v) => setTest(t, { score: v })} />
                <label className="mt-1.5 flex items-center gap-2 text-xs text-muted">
                  <input type="checkbox" checked={test(t)?.planned ?? false} onChange={(e) => setTest(t, { planned: e.target.checked })} />
                  {test(t)?.score != null ? "Retake planned" : "Planning to take it"}
                </label>
              </div>
            ))}
          </div>
        </fieldset>
        <SelectField label="Intake" value={value.intake ?? null} placeholder="Choose an intake" options={intakes.map((i) => ({ value: i, label: i }))} help={help("intake")} onChange={(v) => onChange({ intake: v })} />
      </div>

      <details className="rounded-2xl bg-surface-2 px-4 py-3">
        <summary className="cursor-pointer text-sm font-medium">More details (optional)</summary>
        <div className="mt-3 grid gap-4">
          <NumberField label="Budget per year (USD)" value={value.budget_usd ?? null} min={0} max={10_000_000} step={500} onCommit={(v) => onChange({ budget_usd: v == null ? null : Math.round(v) })} />
          <NumberField label="Years of work" value={value.work_years ?? null} min={0} max={60} step={0.5} onCommit={(v) => onChange({ work_years: v })} />
          <SelectField label="Kind of work" value={value.work_field ?? null} options={WORK} help="How close it is to what you want to study." onChange={(v) => onChange({ work_field: v as ApiProfile["work_field"] })} />
          <div>
            <p className="text-sm font-medium">Funding</p>
            <div className="mt-2">
              <Pills label="Funding" value={value.funding ?? null} options={[{ value: "self", label: "Self-funded" }, { value: "scholarship", label: "Scholarship" }, { value: "unsure", label: "Not sure" }, { value: null, label: "Not set" }]} onChange={(v) => onChange({ funding: v })} />
            </div>
          </div>
          <div>
            <p className="text-sm font-medium">Documents ready</p>
            <div className="mt-2">
              <Pills label="Documents ready" value={value.documents_ready ?? null} options={[{ value: true, label: "Yes" }, { value: false, label: "No" }, { value: null, label: "Not sure" }]} onChange={(v) => onChange({ documents_ready: v })} />
            </div>
          </div>
          {valueText("exams", value) ? <p className="text-sm"><span className="text-muted">Entrance exams: </span>{valueText("exams", value)} <span className="text-xs text-muted">(edit them on the profile page)</span></p> : null}
        </div>
      </details>
    </div>
  );
}
