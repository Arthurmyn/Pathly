"use client";

import { useState, type FormEvent } from "react";
import { slugOf, type AdminUniversity, type ProgrammeIn } from "@/lib/admin-api";
import { Field, inputClass, Select } from "./form-controls";
import { Button } from "./ui";

export type ProgrammeDraft = Omit<ProgrammeIn, "university_id"> & { university_id: number | null };

export const EMPTY_PROGRAMME: ProgrammeDraft = { university_id: null, slug: "", name: "", level: "master", field: "", language: "English", format: "on_campus", official_url: "" };

const LEVELS = [
  { value: "master", label: "Master's" },
  { value: "bachelor", label: "Bachelor's" },
  { value: "phd", label: "PhD" },
];
const FORMATS = [
  { value: "on_campus", label: "On campus" },
  { value: "online", label: "Online" },
  { value: "hybrid", label: "Hybrid" },
];

/** The fields of a programme. The slug follows the name until it is edited by hand. */
export function ProgrammeForm({
  initial,
  universities,
  submitLabel,
  saving,
  error,
  onSubmit,
}: {
  initial: ProgrammeDraft;
  universities: AdminUniversity[];
  submitLabel: string;
  saving: boolean;
  error: string | null;
  onSubmit: (fields: ProgrammeIn) => void;
}) {
  const [draft, setDraft] = useState<ProgrammeDraft>(initial);
  const [slugEdited, setSlugEdited] = useState(initial.slug !== "");
  const set = (patch: Partial<ProgrammeDraft>) => setDraft((d) => ({ ...d, ...patch }));
  const ready = draft.university_id !== null && draft.name.trim() && draft.slug && draft.field.trim() && draft.language.trim() && /^https?:\/\/\S+$/.test(draft.official_url.trim());

  function submit(e: FormEvent) {
    e.preventDefault();
    if (!ready || draft.university_id === null) return;
    onSubmit({ ...draft, university_id: draft.university_id, name: draft.name.trim(), field: draft.field.trim(), language: draft.language.trim(), official_url: draft.official_url.trim() });
  }

  return (
    <form className="space-y-3" onSubmit={submit}>
      <div className="text-sm font-medium">
        <span>University</span>
        <Select
          label="University"
          placeholder="Choose a university"
          value={draft.university_id === null ? null : String(draft.university_id)}
          options={universities.map((u) => ({ value: String(u.id), label: `${u.name} (${u.country})` }))}
          onChange={(v) => v && set({ university_id: Number(v) })}
        />
      </div>
      <Field label="Name"><input className={inputClass} value={draft.name} onChange={(e) => set({ name: e.target.value, ...(slugEdited ? {} : { slug: slugOf(e.target.value) }) })} placeholder="MSc Data Science" required /></Field>
      <Field label="Slug" help="Used in the programme's address: lower-case letters, digits and hyphens.">
        <input className={inputClass} value={draft.slug} onChange={(e) => { setSlugEdited(true); set({ slug: slugOf(e.target.value) }); }} required />
      </Field>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="text-sm font-medium">
          <span>Level</span>
          <Select label="Level" placeholder={null} value={draft.level} options={LEVELS} onChange={(v) => v && set({ level: v as ProgrammeDraft["level"] })} />
        </div>
        <div className="text-sm font-medium">
          <span>Format</span>
          <Select label="Format" placeholder={null} value={draft.format} options={FORMATS} onChange={(v) => v && set({ format: v as ProgrammeDraft["format"] })} />
        </div>
      </div>
      <Field label="Field of study"><input className={inputClass} value={draft.field} onChange={(e) => set({ field: e.target.value })} placeholder="Computer Science" required /></Field>
      <Field label="Language of instruction"><input className={inputClass} value={draft.language} onChange={(e) => set({ language: e.target.value })} required /></Field>
      <Field label="Official page"><input className={inputClass} type="url" value={draft.official_url} onChange={(e) => set({ official_url: e.target.value })} placeholder="https://" required /></Field>
      {error ? <p role="alert" className="text-sm" style={{ color: "var(--danger)" }}>{error}</p> : null}
      <Button type="submit" disabled={saving || !ready}>{saving ? "Saving…" : submitLabel}</Button>
    </form>
  );
}
