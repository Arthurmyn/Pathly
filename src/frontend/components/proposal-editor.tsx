"use client";

import { useState } from "react";
import { countriesOf } from "@/lib/countries";
import { useAllProgrammes } from "@/lib/use-catalogue";
import { intakeOptions } from "@/lib/intake";
import { useI18n } from "@/lib/i18n/store";
import { valueText } from "@/lib/onboarding";
import type { ApiProfile } from "@/lib/profile-api";
import { GPA_SCALES } from "@/lib/profile-fields";
import { MultiSelect, NumberField, Pills, SelectField, TextField } from "./form-controls";

const DEGREES = ["high_school", "bachelor", "master"] as const;
const TARGETS = ["bachelor", "master", "phd"] as const;
const WORK = ["same", "related", "other"] as const;
type Test = "ielts" | "toefl";
const TEST_RANGE: { [t in Test]: { max: number; step: number } } = { ielts: { max: 9, step: 0.5 }, toefl: { max: 120, step: 1 } };

/**
 * The profile the onboarding chat proposes, as the API stores it, for the applicant to check and
 * correct before confirming (S1). Required fields that are still empty say so.
 */
export function ProposalEditor({ value, missing, today, onChange }: { value: ApiProfile; missing: string[]; today: string; onChange: (patch: Partial<ApiProfile>) => void }) {
  const [catalogue] = useAllProgrammes();
  const countries = catalogue.status === "ready" ? countriesOf(catalogue.data) : [];
  const t = useI18n();
  const { m } = t;
  const pm = m.profile;
  const NEEDED = pm.needed;
  const SCALES = GPA_SCALES.map((s) => ({ value: String(s), label: t.f(pm.outOf, { n: s }) }));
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

  function test(k: Test) {
    return (value.language_tests ?? []).find((x) => x.test === k);
  }
  function setTest(k: Test, patch: { score?: number | null; planned?: boolean }) {
    const before = test(k);
    const score = patch.score !== undefined ? patch.score : before?.score ?? null;
    const planned = patch.planned ?? before?.planned ?? false;
    const others = (value.language_tests ?? []).filter((x) => x.test !== k);
    // A test needs a score or a plan; one with neither is left out.
    const entry = score == null && !planned ? [] : [{ test: k, score, planned, sections: score != null ? before?.sections ?? null : null }];
    onChange({ language_tests: [...others, ...entry].sort((a, b) => a.test.localeCompare(b.test)) });
  }

  return (
    <div className="space-y-4">
      <div className="grid gap-4">
        <SelectField label={pm.fields.current_degree} value={value.current_degree ?? null} options={DEGREES.map((d) => ({ value: d, label: pm.degree[d] }))} help={help("current_degree")} onChange={(v) => onChange({ current_degree: v as ApiProfile["current_degree"] })} />
        <SelectField label={pm.fields.target_level} value={value.target_level ?? null} options={TARGETS.map((l) => ({ value: l, label: m.level[l] }))} help={help("target_level")} onChange={(v) => onChange({ target_level: v as ApiProfile["target_level"] })} />
        <TextField label={pm.fields.field} value={value.field ?? null} placeholder={pm.fieldHint} help={help("field")} onChange={(v) => onChange({ field: v })} />
        <div className="text-sm font-medium">
          <span>{pm.fields.target_countries}</span>
          <MultiSelect label={pm.fields.target_countries} placeholder={pm.chooseCountries} value={value.target_countries ?? []} options={countries} onChange={(v) => onChange({ target_countries: v })} />
          {missing.includes("target_countries") ? <span className="mt-1 block text-xs font-normal text-muted">{NEEDED}</span> : null}
        </div>
        <div className="grid grid-cols-2 gap-3">
          <NumberField label={pm.fields.gpa} value={value.gpa?.value ?? null} min={0} max={gpaScale} step={gpaScale <= 5 ? 0.01 : 0.1} help={help("gpa")} onCommit={(v) => onChange({ gpa: v == null ? null : { value: v, scale: gpaScale } })} />
          <SelectField label={pm.gpaScale} value={String(gpaScale)} options={SCALES} onChange={changeScale} />
        </div>
        <fieldset>
          <legend className="text-sm font-medium">{pm.fields.language_tests}</legend>
          {missing.includes("language_tests") ? <p className="text-xs text-muted">{NEEDED} {pm.neededTest}</p> : null}
          <div className="mt-1 grid grid-cols-2 gap-3">
            {(["ielts", "toefl"] as const).map((k) => (
              <div key={k}>
                <NumberField compact label={t.f(pm.testScore, { test: k.toUpperCase() })} value={test(k)?.score ?? null} min={0} max={TEST_RANGE[k].max} step={TEST_RANGE[k].step} exact onCommit={(v) => setTest(k, { score: v })} />
                <label className="mt-1.5 flex items-center gap-2 text-xs text-muted">
                  <input type="checkbox" checked={test(k)?.planned ?? false} onChange={(e) => setTest(k, { planned: e.target.checked })} />
                  {test(k)?.score != null ? pm.retakePlanned : pm.planning}
                </label>
              </div>
            ))}
          </div>
        </fieldset>
        <SelectField label={pm.fields.intake} value={value.intake ?? null} placeholder={pm.chooseIntake} options={intakes.map((i) => ({ value: i, label: i }))} help={help("intake")} onChange={(v) => onChange({ intake: v })} />
      </div>

      <details className="rounded-2xl bg-surface-2 px-4 py-3">
        <summary className="cursor-pointer text-sm font-medium">{pm.moreDetails}</summary>
        <div className="mt-3 grid gap-4">
          <NumberField label={pm.budget} value={value.budget_usd ?? null} min={0} max={10_000_000} step={500} onCommit={(v) => onChange({ budget_usd: v == null ? null : Math.round(v) })} />
          <NumberField label={pm.fields.work_years} value={value.work_years ?? null} min={0} max={60} step={0.5} onCommit={(v) => onChange({ work_years: v })} />
          <SelectField label={pm.fields.work_field} value={value.work_field ?? null} options={WORK.map((w) => ({ value: w, label: pm.workOption[w] }))} help={pm.workCloseShort} onChange={(v) => onChange({ work_field: v as ApiProfile["work_field"] })} />
          <div>
            <p className="text-sm font-medium">{pm.fields.funding}</p>
            <div className="mt-2">
              <Pills label={pm.fields.funding} value={value.funding ?? null} options={[{ value: "self", label: pm.funding.self }, { value: "scholarship", label: pm.funding.scholarship }, { value: "unsure", label: pm.funding.unsure }, { value: null, label: pm.notSet }]} onChange={(v) => onChange({ funding: v })} />
            </div>
          </div>
          <div>
            <p className="text-sm font-medium">{pm.fields.documents_ready}</p>
            <div className="mt-2">
              <Pills label={pm.fields.documents_ready} value={value.documents_ready ?? null} options={[{ value: true, label: pm.yes }, { value: false, label: pm.no }, { value: null, label: pm.notSure }]} onChange={(v) => onChange({ documents_ready: v })} />
            </div>
          </div>
          {valueText("exams", value, t) ? <p className="text-sm"><span className="text-muted">{pm.fields.exams}: </span>{valueText("exams", value, t)} <span className="text-xs text-muted">{pm.examsOnProfile}</span></p> : null}
        </div>
      </details>
    </div>
  );
}
