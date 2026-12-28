"use client";

import { useState } from "react";
import { changeStatus, STATUS_ACTION, STATUS_LABEL, type Application, type ApplicationStatus } from "@/lib/tracker-api";
import { messageOf } from "@/lib/use-applications";
import { Button } from "./ui";

/** The status of an application and the steps the API allows next. The status is saved on the server. */
export function StatusControl({ app, token, onChanged }: { app: Application; token: string; onChanged: (a: Application) => void }) {
  const [busy, setBusy] = useState<ApplicationStatus | null>(null);
  const [problem, setProblem] = useState<string | null>(null);

  async function go(status: ApplicationStatus) {
    setBusy(status);
    setProblem(null);
    try {
      onChanged(await changeStatus(app.id, status, token));
    } catch (e) {
      setProblem(messageOf(e, "The status could not be saved."));
    } finally {
      setBusy(null);
    }
  }

  return (
    <div data-application={app.id} data-status={app.status}>
      <p className="text-sm">
        Status: <strong data-testid="application-status">{STATUS_LABEL[app.status]}</strong>
      </p>
      {app.next_statuses.length ? (
        <div className="mt-2 flex flex-wrap gap-2">
          {app.next_statuses.map((s) => (
            <Button key={s} variant={s === "withdrawn" ? "ghost" : "secondary"} disabled={busy !== null} onClick={() => go(s)}>
              {busy === s ? "Saving…" : STATUS_ACTION[s]}
            </Button>
          ))}
        </div>
      ) : null}
      {problem ? <p role="alert" className="mt-2 text-sm text-danger">{problem}</p> : null}
    </div>
  );
}
