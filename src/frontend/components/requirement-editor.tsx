"use client";

import { useState, type FormEvent } from "react";
import { adminErrorText, allPages, nextStatuses, parseValue, statusChangeProblem, valueText, type AdminProgrammeDetail, type AdminRequirement, type AdminSource, type LogEntry, type RecordStatus, type RequirementFields } from "@/lib/admin-api";
import { api } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { formatDate } from "@/lib/dates";
import { STATUS_HELP, STATUS_LABEL } from "@/lib/status";
import { useLoad } from "@/lib/use-catalogue";
import { RequirementForm } from "./admin-requirement-form";
import { StatusBadge } from "./badges";
import { Field, inputClass, Select } from "./form-controls";
import { IconLink } from "./icons";
import { Button, Callout, Card, EmptyState, LinkButton, PageHeader } from "./ui";

interface Loaded {
  requirement: AdminRequirement;
  programme: AdminProgrammeDetail;
  sources: AdminSource[];
  log: LogEntry[];
}

const VERB: Record<RecordStatus, string> = {
  verified: "Mark Verified",
  unverified: "Mark Unverified",
  stale: "Mark Stale",
  conflict: "Mark Conflict",
  missing: "Mark Missing",
};

async function load(id: number, token: string | null, signal: AbortSignal): Promise<Loaded> {
  const path = { requirement_id: id };
  const [requirement, sources, log] = await Promise.all([
    api.request("get", "/admin/requirements/{requirement_id}", { token, path, signal }),
    allPages((limit, offset) => api.request("get", "/admin/sources", { token, query: { limit, offset }, signal })),
    api.request("get", "/admin/requirements/{requirement_id}/log", { token, path, signal }),
  ]);
  const programme = await api.request("get", "/admin/programmes/{programme_id}", { token, path: { programme_id: requirement.programme_id }, signal });
  return { requirement, programme, sources, log };
}

/**
 * One requirement for the administrator (DIP-64): its content and source, the status change with
 * a note (written to the verification log by the API) and the log itself.
 */
export function RequirementEditor({ id }: { id: string }) {
  const token = useAuth().session?.token ?? null;
  const numeric = /^\d+$/.test(id) ? Number(id) : null;
  const [data, reload] = useLoad(`requirement:${id}:${token}`, (signal) => (numeric === null ? Promise.reject(new Error("not a number")) : load(numeric, token, signal)));
  const [added, setAdded] = useState<AdminSource[]>([]);
  const [message, setMessage] = useState<string | null>(null);

  if (numeric === null) return <NotFound />;
  if (data.status === "loading") return <div><h1 className="sr-only">Requirement</h1><p className="text-sm text-muted" role="status" aria-busy="true">Loading the record…</p></div>;
  if (data.status === "error") {
    if (data.error.status === 404) return <NotFound />;
    return (
      <div>
        <h1 className="sr-only">Requirement</h1>
        <Callout tone="warn"><span role="alert">{adminErrorText(data.error, "load the record")}</span></Callout>
        <div className="mt-3"><Button variant="secondary" onClick={reload}>Try again</Button></div>
      </div>
    );
  }

  const { requirement: r, programme, log } = data.data;
  const sources = [...data.data.sources, ...added.filter((a) => !data.data.sources.some((s) => s.id === a.id))];
  const source = sources.find((s) => s.id === r.source_id) ?? null;
  const done = (text: string) => {
    setMessage(text);
    reload();
  };

  return (
    <div>
      <PageHeader title={r.label} subtitle={`${programme.name} · ${r.pathway}`} actions={<StatusBadge status={r.status} />} />
      {message ? <div className="mb-4"><Callout><span role="status">{message}</span></Callout></div> : null}

      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <h2 className="font-semibold">Status</h2>
          <p className="mt-1 text-sm text-muted">{STATUS_HELP[r.status]}</p>
          <dl className="mt-3 grid grid-cols-[8rem_1fr] gap-y-1 text-sm">
            <dt className="text-muted">Value</dt><dd>{valueText(r.value) || "none"}</dd>
            <dt className="text-muted">Source</dt>
            <dd>
              {source ? (
                <a href={source.url} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1 text-primary underline-offset-2 hover:underline">
                  <IconLink size={12} /> {source.title}
                </a>
              ) : "unknown"}
              {source ? <span className="ml-2 text-muted">Tier {source.tier}</span> : null}
            </dd>
            <dt className="text-muted">Verified on</dt><dd>{formatDate(r.verified_at ?? null)}</dd>
            <dt className="text-muted">Valid until</dt><dd>{formatDate(r.valid_until ?? null)}</dd>
            {r.conflict_note ? (<><dt className="text-muted">Conflict</dt><dd>{r.conflict_note}</dd></>) : null}
          </dl>
          <StatusChange key={`${r.status}-${log.length}`} token={token} requirement={r} tier={source?.tier ?? null} onDone={done} />
        </Card>

        <Card>
          <h2 className="font-semibold">Verification log</h2>
          {log.length === 0 ? (
            <p className="mt-2 text-sm text-muted">No status change is logged for this record yet.</p>
          ) : (
            <ol className="mt-3 space-y-3 text-sm" aria-label="Verification log">
              {[...log].reverse().map((h) => (
                <li key={h.id} data-log={h.id}>
                  <p className="flex flex-wrap items-center gap-2">
                    <StatusBadge status={h.from_status} /> <span aria-hidden="true">→</span> <StatusBadge status={h.to_status} />
                    <span className="text-muted">{formatDate(h.at.slice(0, 10))} · {h.admin_email ?? h.actor}</span>
                  </p>
                  {h.note ? <p className="mt-1 text-muted">{h.note}</p> : null}
                </li>
              ))}
            </ol>
          )}
        </Card>

        <Card className="lg:col-span-2">
          <h2 className="font-semibold">Record</h2>
          <p className="mt-1 text-sm text-muted">Changing what the record says or its source takes away its verification: it becomes Unverified (Missing without a value), and the change is logged.</p>
          <div className="mt-3 max-w-xl">
            <EditRecord key={`${r.status}-${log.length}`} token={token} requirement={r} sources={sources} onSourceAdded={(s) => setAdded((a) => [...a, s])} onDone={done} />
          </div>
        </Card>
      </div>
    </div>
  );
}

function NotFound() {
  return <EmptyState level={1} title="Requirement not found" action={<LinkButton href="/admin/queue">Back to the queue</LinkButton>} />;
}

function StatusChange({ token, requirement: r, tier, onDone }: { token: string | null; requirement: AdminRequirement; tier: number | null; onDone: (text: string) => void }) {
  const options = nextStatuses(r.status);
  const [target, setTarget] = useState<RecordStatus>(options[0]);
  const [note, setNote] = useState("");
  const [value, setValue] = useState("");
  const [validUntil, setValidUntil] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const problem = statusChangeProblem(target, { value: r.value, tier }, { note, value });

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (problem) return;
    setSaving(true);
    setError(null);
    try {
      const body: { status: RecordStatus; note: string | null; value?: unknown; valid_until?: string | null } = { status: target, note: note.trim() || null };
      if (target === "unverified" && value.trim()) body.value = parseValue(r.operator, value);
      if (target === "verified" && validUntil) body.valid_until = validUntil;
      const result = await api.request("patch", "/admin/requirements/{requirement_id}/status", { token, path: { requirement_id: r.id }, body });
      onDone(`${STATUS_LABEL[result.from_status]} → ${STATUS_LABEL[result.to_status]}. The change is in the verification log.`);
    } catch (err) {
      setError(adminErrorText(err, "change the status"));
      setSaving(false);
    }
  }

  return (
    <form className="mt-4 space-y-3 border-t border-line pt-4" onSubmit={submit} aria-label="Change status">
      <div className="text-sm font-medium">
        <span>New status</span>
        <Select
          label="New status"
          placeholder={null}
          value={target}
          options={options.map((s) => ({ value: s, label: s === r.status ? `${STATUS_LABEL[s]} again (re-verify)` : STATUS_LABEL[s] }))}
          onChange={(v) => v && setTarget(v as RecordStatus)}
        />
      </div>
      {target === "unverified" ? (
        <Field label="Value from the source" help={r.value == null ? "Required: the value you read on the source." : "Optional: leave empty to keep the stored value."}>
          <input className={inputClass} value={value} onChange={(e) => setValue(e.target.value)} placeholder={valueText(r.value) || "7.0"} />
        </Field>
      ) : null}
      {target === "verified" ? (
        <Field label="Valid until (optional)" help="Leave empty for 180 days from today.">
          <input className={inputClass} type="date" value={validUntil} onChange={(e) => setValidUntil(e.target.value)} />
        </Field>
      ) : null}
      <Field label={target === "conflict" ? "Note: which sources disagree" : "Note for the log"}>
        <textarea className={inputClass} rows={2} maxLength={2000} value={note} onChange={(e) => setNote(e.target.value)} placeholder="What did you check on the source?" />
      </Field>
      {problem ? <p className="text-sm text-muted">{problem}</p> : null}
      {error ? <p role="alert" className="text-sm" style={{ color: "var(--danger)" }}>{error}</p> : null}
      <Button type="submit" disabled={saving || problem !== null}>{saving ? "Saving…" : VERB[target]}</Button>
    </form>
  );
}

function EditRecord({ token, requirement: r, sources, onSourceAdded, onDone }: { token: string | null; requirement: AdminRequirement; sources: AdminSource[]; onSourceAdded: (s: AdminSource) => void; onDone: (text: string) => void }) {
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save(fields: RequirementFields) {
    setSaving(true);
    setError(null);
    try {
      const saved = await api.request("patch", "/admin/requirements/{requirement_id}", { token, path: { requirement_id: r.id }, body: fields });
      onDone(saved.status === r.status ? "Saved." : `Saved. The record is now ${STATUS_LABEL[saved.status]}; the change is in the verification log.`);
    } catch (err) {
      setError(adminErrorText(err, "save the record"));
      setSaving(false);
    }
  }

  const initial = {
    source_id: r.source_id,
    kind: r.kind as RequirementFields["kind"],
    label: r.label,
    operator: r.operator as RequirementFields["operator"],
    value: r.value,
    test: (r.test ?? null) as RequirementFields["test"],
    section_min: r.section_min ?? null,
    unit: r.unit ?? null,
    pathway: r.pathway,
  };
  return <RequirementForm token={token} initial={initial} sources={sources} onSourceAdded={onSourceAdded} submitLabel="Save record" saving={saving} error={error} onSubmit={save} />;
}
