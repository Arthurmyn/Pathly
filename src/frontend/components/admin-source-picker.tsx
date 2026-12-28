"use client";

import { useState, type FormEvent } from "react";
import { adminErrorText, type AdminSource } from "@/lib/admin-api";
import { api } from "@/lib/api/client";
import { Field, inputClass, Select } from "./form-controls";
import { Button } from "./ui";

const TIERS = [
  { value: "1", label: "Tier 1: official page or document" },
  { value: "2", label: "Tier 2: official secondary material" },
  { value: "3", label: "Tier 3: third party or forum" },
];

const host = (url: string) => url.replace(/^https?:\/\//, "").split("/")[0];

/** Choose the record's source, or add a new one (`POST /admin/sources`) and choose it. */
export function SourcePicker({
  token,
  sources,
  value,
  onChange,
  onAdded,
}: {
  token: string | null;
  sources: AdminSource[];
  value: number | null;
  onChange: (id: number) => void;
  onAdded: (source: AdminSource) => void;
}) {
  const [adding, setAdding] = useState(false);
  const [url, setUrl] = useState("");
  const [title, setTitle] = useState("");
  const [tier, setTier] = useState("1");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function add(e: FormEvent) {
    e.preventDefault();
    e.stopPropagation();
    setSaving(true);
    setError(null);
    try {
      const source = await api.request("post", "/admin/sources", { token, body: { url: url.trim(), title: title.trim(), tier: Number(tier) } });
      onAdded(source);
      onChange(source.id);
      setAdding(false);
      setUrl("");
      setTitle("");
    } catch (err) {
      setError(adminErrorText(err, "add the source"));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-2">
      <div className="text-sm font-medium">
        <span>Source</span>
        <Select
          label="Source"
          placeholder="Choose a source"
          value={value === null ? null : String(value)}
          options={sources.map((s) => ({ value: String(s.id), label: `${s.title} (${host(s.url)}, Tier ${s.tier})` }))}
          onChange={(v) => v && onChange(Number(v))}
        />
      </div>
      {adding ? (
        // A nested form is not allowed in HTML, so this is a group submitted by its own button.
        <div className="space-y-2 rounded-xl border border-line bg-bg p-3" role="group" aria-label="New source">
          <Field label="Page URL"><input className={inputClass} value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://" /></Field>
          <Field label="Title"><input className={inputClass} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Admissions page of the programme" /></Field>
          <div className="text-sm font-medium">
            <span>Tier</span>
            <Select label="Tier" placeholder={null} value={tier} options={TIERS} onChange={(v) => setTier(v ?? "1")} />
          </div>
          {error ? <p role="alert" className="text-sm" style={{ color: "var(--danger)" }}>{error}</p> : null}
          <div className="flex gap-2">
            <Button type="button" variant="secondary" disabled={saving || !url.trim() || !title.trim()} onClick={add}>Add source</Button>
            <Button type="button" variant="ghost" onClick={() => setAdding(false)}>Cancel</Button>
          </div>
        </div>
      ) : (
        <button type="button" className="text-sm text-primary underline-offset-2 hover:underline" onClick={() => setAdding(true)}>Add a new source</button>
      )}
    </div>
  );
}
