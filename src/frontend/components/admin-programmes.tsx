"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { adminErrorText, allPages, type ProgrammeIn } from "@/lib/admin-api";
import { api } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { useLoad } from "@/lib/use-catalogue";
import { EMPTY_PROGRAMME, ProgrammeForm } from "./admin-programme-form";
import { Button, Callout, Card, EmptyState, PageHeader } from "./ui";

const LEVEL: Record<string, string> = { master: "Master's", bachelor: "Bachelor's", phd: "PhD" };

/** Programmes for the administrator (DIP-64): the list and a form to add one. */
export function AdminProgrammes() {
  const token = useAuth().session?.token ?? null;
  const router = useRouter();
  const [data, reload] = useLoad(`admin-programmes:${token}`, async (signal) => {
    const [programmes, universities] = await Promise.all([
      allPages((limit, offset) => api.request("get", "/admin/programmes", { token, query: { limit, offset }, signal })),
      allPages((limit, offset) => api.request("get", "/admin/universities", { token, query: { limit, offset }, signal })),
    ]);
    return { programmes, universities };
  });
  const [adding, setAdding] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const header = <PageHeader title="Programmes" subtitle="Add a programme, then its requirements from the official page." actions={adding ? null : <Button onClick={() => setAdding(true)}>Add programme</Button>} />;
  if (data.status === "loading") return <div>{header}<p className="text-sm text-muted" aria-busy="true">Loading the programmes…</p></div>;
  if (data.status === "error") {
    return (
      <div>
        {header}
        <Callout tone="warn"><span role="alert">{adminErrorText(data.error, "load the programmes")}</span></Callout>
        <div className="mt-3"><Button variant="secondary" onClick={reload}>Try again</Button></div>
      </div>
    );
  }
  const { programmes, universities } = data.data;
  const universityOf = (id: number) => universities.find((u) => u.id === id)?.name ?? "";

  async function create(fields: ProgrammeIn) {
    setSaving(true);
    setError(null);
    try {
      const created = await api.request("post", "/admin/programmes", { token, body: fields });
      router.push(`/admin/programmes/${created.id}`);
    } catch (err) {
      setError(adminErrorText(err, "add the programme"));
      setSaving(false);
    }
  }

  return (
    <div>
      {header}
      {adding ? (
        <Card className="mb-5 max-w-xl">
          <h2 className="font-semibold">New programme</h2>
          <div className="mt-3">
            <ProgrammeForm initial={EMPTY_PROGRAMME} universities={universities} submitLabel="Add programme" saving={saving} error={error} onSubmit={create} />
          </div>
          <Button variant="ghost" className="mt-2" onClick={() => setAdding(false)}>Cancel</Button>
        </Card>
      ) : null}
      {programmes.length === 0 ? (
        <EmptyState title="No programmes yet">Add the first programme from its official page.</EmptyState>
      ) : (
        <div tabIndex={0} role="region" aria-label="Table, scrolls sideways on small screens" className="relative overflow-x-auto rounded-[20px] border border-line bg-surface shadow-[var(--shadow)]">
          <table className="w-full min-w-[40rem] text-left text-sm">
            <thead className="border-b border-line text-muted">
              <tr>
                <th className="px-3 py-2 font-medium">Programme</th>
                <th className="px-3 py-2 font-medium">University</th>
                <th className="px-3 py-2 font-medium">Level</th>
                <th className="px-3 py-2 font-medium">Field</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {programmes.map((p) => (
                <tr key={p.id}>
                  <td className="px-3 py-3"><Link href={`/admin/programmes/${p.id}`} className="font-medium text-primary hover:underline">{p.name}</Link></td>
                  <td className="px-3 py-3">{universityOf(p.university_id)}</td>
                  <td className="px-3 py-3">{LEVEL[p.level] ?? p.level}</td>
                  <td className="px-3 py-3 text-muted">{p.field}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
