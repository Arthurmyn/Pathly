"use client";

import Link from "next/link";
import { useState } from "react";
import { adminErrorText, allPages, valueText, type AdminSource, type ProgrammeIn, type RequirementFields } from "@/lib/admin-api";
import { api } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { formatDate } from "@/lib/dates";
import { useLoad } from "@/lib/use-catalogue";
import { ProgrammeForm } from "./admin-programme-form";
import { EMPTY_REQUIREMENT, RequirementForm } from "./admin-requirement-form";
import { StatusBadge } from "./badges";
import { Button, Callout, Card, EmptyState, LinkButton, PageHeader } from "./ui";

/** One programme for the administrator (DIP-64): edit it, see its requirements, add one. */
export function AdminProgramme({ id }: { id: string }) {
  const token = useAuth().session?.token ?? null;
  const numeric = /^\d+$/.test(id) ? Number(id) : null;
  const [data, reload] = useLoad(`admin-programme:${id}:${token}`, async (signal) => {
    if (numeric === null) throw new Error("not a number");
    const [programme, universities, sources] = await Promise.all([
      api.request("get", "/admin/programmes/{programme_id}", { token, path: { programme_id: numeric }, signal }),
      allPages((limit, offset) => api.request("get", "/admin/universities", { token, query: { limit, offset }, signal })),
      allPages((limit, offset) => api.request("get", "/admin/sources", { token, query: { limit, offset }, signal })),
    ]);
    return { programme, universities, sources };
  });
  const [added, setAdded] = useState<AdminSource[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [editError, setEditError] = useState<string | null>(null);
  const [newError, setNewError] = useState<string | null>(null);
  const [saving, setSaving] = useState<"programme" | "requirement" | null>(null);
  const [formKey, setFormKey] = useState(0);

  const notFound = <EmptyState level={1} title="Programme not found" action={<LinkButton href="/admin/programmes">All programmes</LinkButton>} />;
  if (numeric === null) return notFound;
  if (data.status === "loading") return <div><h1 className="sr-only">Programme</h1><p className="text-sm text-muted" role="status" aria-busy="true">Loading the programme…</p></div>;
  if (data.status === "error") {
    if (data.error.status === 404) return notFound;
    return (
      <div>
        <h1 className="sr-only">Programme</h1>
        <Callout tone="warn"><span role="alert">{adminErrorText(data.error, "load the programme")}</span></Callout>
        <div className="mt-3"><Button variant="secondary" onClick={reload}>Try again</Button></div>
      </div>
    );
  }
  const { programme: p, universities } = data.data;
  const sources = [...data.data.sources, ...added.filter((a) => !data.data.sources.some((s) => s.id === a.id))];
  const university = universities.find((u) => u.id === p.university_id);

  async function update(fields: ProgrammeIn) {
    setSaving("programme");
    setEditError(null);
    try {
      await api.request("patch", "/admin/programmes/{programme_id}", { token, path: { programme_id: p.id }, body: fields });
      setMessage("Programme saved.");
      reload();
    } catch (err) {
      setEditError(adminErrorText(err, "save the programme"));
    } finally {
      setSaving(null);
    }
  }

  async function addRequirement(fields: RequirementFields) {
    setSaving("requirement");
    setNewError(null);
    try {
      const created = await api.request("post", "/admin/programmes/{programme_id}/requirements", { token, path: { programme_id: p.id }, body: fields });
      setMessage(`Requirement added as ${created.status === "missing" ? "Missing" : "Unverified"}. Open it to verify.`);
      setFormKey((k) => k + 1);
      reload();
    } catch (err) {
      setNewError(adminErrorText(err, "add the requirement"));
    } finally {
      setSaving(null);
    }
  }

  return (
    <div>
      <PageHeader title={p.name} subtitle={university ? `${university.name} · ${university.country}` : undefined} />
      {message ? <div className="mb-4"><Callout><span role="status">{message}</span></Callout></div> : null}

      <Card>
        <h2 className="font-semibold">Requirements</h2>
        {p.requirements.length === 0 ? (
          <p className="mt-2 text-sm text-muted">No requirements yet. Add them below from the official page.</p>
        ) : (
          <ul className="mt-3 divide-y divide-line text-sm">
            {p.requirements.map((r) => (
              <li key={r.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <span>
                  <Link href={`/admin/requirements/${r.id}`} className="font-medium text-primary hover:underline">{r.label}</Link>
                  <span className="ml-2 text-muted">{valueText(r.value) || "no value"} · {r.pathway}</span>
                </span>
                <span className="flex items-center gap-2">
                  <span className="text-xs text-muted">{r.verified_at ? `Verified ${formatDate(r.verified_at)}` : ""}</span>
                  <StatusBadge status={r.status} />
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <div className="mt-5 grid gap-5 lg:grid-cols-2">
        <Card>
          <h2 className="font-semibold">Add a requirement</h2>
          <p className="mt-1 text-sm text-muted">It is saved as Unverified with a value, or Missing without one. Verify it on its own page.</p>
          <div className="mt-3">
            <RequirementForm key={formKey} token={token} initial={EMPTY_REQUIREMENT} sources={sources} onSourceAdded={(s) => setAdded((a) => [...a, s])} submitLabel="Add requirement" saving={saving === "requirement"} error={newError} onSubmit={addRequirement} />
          </div>
        </Card>
        <Card>
          <h2 className="font-semibold">Programme</h2>
          <div className="mt-3">
            <ProgrammeForm
              key={`${p.slug}-${p.name}-${p.official_url}`}
              initial={{ university_id: p.university_id, slug: p.slug, name: p.name, level: p.level as ProgrammeIn["level"], field: p.field, language: p.language, format: p.format as ProgrammeIn["format"], official_url: p.official_url }}
              universities={universities}
              submitLabel="Save programme"
              saving={saving === "programme"}
              error={editError}
              onSubmit={update}
            />
          </div>
        </Card>
      </div>
    </div>
  );
}
