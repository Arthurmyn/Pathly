"use client";

import { useState, type FormEvent } from "react";
import { parseValue, valueText, type AdminSource, type RequirementFields } from "@/lib/admin-api";
import { Field, inputClass, Select } from "./form-controls";
import { SourcePicker } from "./admin-source-picker";
import { Button } from "./ui";

type Kind = RequirementFields["kind"];
type Operator = RequirementFields["operator"];

const KINDS: { value: Kind; label: string; operator: Operator }[] = [
  { value: "degree_required", label: "Degree", operator: "in" },
  { value: "gpa_min", label: "Minimum GPA (4.0 scale)", operator: "gte" },
  { value: "language_min", label: "Language test minimum", operator: "gte" },
  { value: "exam_required", label: "Exam", operator: "eq" },
  { value: "work_experience_min", label: "Work experience (years)", operator: "gte" },
  { value: "documents_ready", label: "Documents", operator: "eq" },
];
const OPERATORS: { value: Operator; label: string }[] = [
  { value: "gte", label: "at least" },
  { value: "lte", label: "at most" },
  { value: "eq", label: "equals" },
  { value: "in", label: "one of (comma-separated)" },
];

export type RequirementDraft = Omit<RequirementFields, "source_id"> & { source_id: number | null };

export const EMPTY_REQUIREMENT: RequirementDraft = { source_id: null, kind: "gpa_min", label: "", operator: "gte", value: null, test: null, section_min: null, unit: null, pathway: "Standard entry" };

/**
 * The content of a requirement: kind, label, rule, value, source and pathway. Its status is not
 * here: it changes only through the status panel, so every change is logged.
 */
export function RequirementForm({
  token,
  initial,
  sources,
  onSourceAdded,
  submitLabel,
  saving,
  error,
  valueHelp,
  onSubmit,
}: {
  token: string | null;
  initial: RequirementDraft;
  sources: AdminSource[];
  onSourceAdded: (s: AdminSource) => void;
  submitLabel: string;
  saving: boolean;
  error: string | null;
  valueHelp?: string;
  onSubmit: (fields: RequirementFields) => void;
}) {
  const [draft, setDraft] = useState<RequirementDraft>(initial);
  const [valueInput, setValueInput] = useState(valueText(initial.value));
  const set = (patch: Partial<RequirementDraft>) => setDraft((d) => ({ ...d, ...patch }));

  function submit(e: FormEvent) {
    e.preventDefault();
    if (draft.source_id === null) return;
    onSubmit({
      ...draft,
      source_id: draft.source_id,
      label: draft.label.trim(),
      pathway: draft.pathway.trim(),
      value: parseValue(draft.operator, valueInput),
      test: draft.kind === "language_min" ? draft.test : null,
      section_min: draft.kind === "language_min" && draft.test === "ielts" ? draft.section_min : null,
      unit: draft.unit?.trim() || null,
    });
  }

  return (
    <form className="space-y-3" onSubmit={submit}>
      <div className="text-sm font-medium">
        <span>Kind</span>
        <Select
          label="Kind"
          placeholder={null}
          value={draft.kind}
          options={KINDS.map((k) => ({ value: k.value, label: k.label }))}
          onChange={(v) => {
            const kind = KINDS.find((k) => k.value === v);
            if (kind) set({ kind: kind.value, operator: kind.operator, test: kind.value === "language_min" ? draft.test ?? "ielts" : null });
          }}
        />
      </div>
      <Field label="Label"><input className={inputClass} value={draft.label} onChange={(e) => set({ label: e.target.value })} placeholder="IELTS Academic" required /></Field>
      {draft.kind === "language_min" ? (
        <div className="text-sm font-medium">
          <span>Test</span>
          <Select label="Test" placeholder={null} value={draft.test ?? "ielts"} options={[{ value: "ielts", label: "IELTS" }, { value: "toefl", label: "TOEFL iBT" }]} onChange={(v) => set({ test: v === "toefl" ? "toefl" : "ielts", section_min: v === "toefl" ? null : draft.section_min })} />
        </div>
      ) : null}
      <div className="text-sm font-medium">
        <span>Rule</span>
        <Select label="Rule" placeholder={null} value={draft.operator} options={OPERATORS} onChange={(v) => v && set({ operator: v as Operator })} />
      </div>
      <Field label="Value" help={valueHelp ?? "Leave empty while the programme's value is not known: the record stays Missing."}>
        <input className={inputClass} value={valueInput} onChange={(e) => setValueInput(e.target.value)} placeholder={draft.operator === "in" ? "bachelor, master" : "7.0"} />
      </Field>
      {draft.kind === "language_min" && draft.test === "ielts" ? (
        <Field label="Minimum in each section (optional)">
          <input className={inputClass} type="number" min={0} max={9} step={0.5} value={draft.section_min ?? ""} onChange={(e) => set({ section_min: e.target.value === "" ? null : Number(e.target.value) })} />
        </Field>
      ) : null}
      <Field label="Unit (optional)"><input className={inputClass} value={draft.unit ?? ""} onChange={(e) => set({ unit: e.target.value })} placeholder="years" /></Field>
      <Field label="Pathway"><input className={inputClass} value={draft.pathway} onChange={(e) => set({ pathway: e.target.value })} required /></Field>
      <SourcePicker token={token} sources={sources} value={draft.source_id} onChange={(id) => set({ source_id: id })} onAdded={onSourceAdded} />
      {error ? <p role="alert" className="text-sm" style={{ color: "var(--danger)" }}>{error}</p> : null}
      <Button type="submit" disabled={saving || draft.source_id === null || !draft.label.trim() || !draft.pathway.trim()}>{saving ? "Saving…" : submitLabel}</Button>
    </form>
  );
}
