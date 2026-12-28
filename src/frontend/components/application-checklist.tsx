"use client";

import { useEffect, useState } from "react";
import { useI18n } from "@/lib/i18n/store";
import { getChecklist, tickItem, withTick, type Application, type Checklist } from "@/lib/tracker-api";
import { messageOf, useApplications } from "@/lib/use-applications";
import { StatusControl } from "./application-status";
import { Button, Callout, EmptyState } from "./ui";

/** The status of the applicant's application for this programme, saved on the server. */
export function ApplicationTracker({ slug }: { slug: string }) {
  const { state, token, replace } = useApplications();
  const { m } = useI18n();
  if (state.status === "loading") return <p className="text-sm text-muted" role="status">{m.common.loading}</p>;
  if (state.status === "signed-out") return <p className="text-sm text-muted">{m.tracker.signInTrack}</p>;
  if (state.status === "error") return <p className="text-sm text-muted">{state.message || m.applications.loadError}</p>;
  const app = state.items.find((a) => a.programme.slug === slug);
  if (!app || !token) return <p className="text-sm text-muted">{m.tracker.notInShortlist}</p>;
  return <StatusControl app={app} token={token} onChanged={replace} />;
}

type Load = { s: "loading" } | { s: "none" } | { s: "error"; message: string } | { s: "ready"; app: Application; list: Checklist };

/** Checklist of the programme's requirements and documents; each tick is saved on the server. */
export function ApplicationChecklist({ slug }: { slug: string }) {
  const { state, token } = useApplications();
  const { m, f } = useI18n();
  const t = m.tracker;
  const app = state.status === "ready" ? state.items.find((a) => a.programme.slug === slug) : undefined;
  const [attempt, setAttempt] = useState(0);
  const [answer, setAnswer] = useState<{ key: string; list: Checklist } | { key: string; error: string } | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const key = `${app?.id ?? ""}#${attempt}`;

  useEffect(() => {
    if (!app || !token) return;
    const controller = new AbortController();
    getChecklist(app.id, token, undefined, controller.signal).then(
      (list) => !controller.signal.aborted && setAnswer({ key, list }),
      (e) => !controller.signal.aborted && setAnswer({ key, error: messageOf(e, "") }),
    );
    return () => controller.abort();
  }, [app, token, key]);

  const load: Load =
    state.status === "error" ? { s: "error", message: state.message }
    : state.status !== "ready" ? { s: "loading" }
    : !app ? { s: "none" }
    : answer?.key !== key ? { s: "loading" }
    : "error" in answer ? { s: "error", message: answer.error }
    : { s: "ready", app, list: answer.list };

  async function tick(a: Application, itemKey: string, done: boolean) {
    if (!token) return;
    setProblem(null);
    try {
      const item = await tickItem(a.id, itemKey, done, token);
      setAnswer((cur) => (cur && "list" in cur ? { key: cur.key, list: withTick(cur.list, item) } : cur));
    } catch (e) {
      setProblem(messageOf(e, t.tickError));
    }
  }

  if (state.status === "signed-out") return <Callout>{t.signInChecklist}</Callout>;
  if (load.s === "loading") return <p className="text-sm text-muted" role="status" aria-busy="true">{t.loadingChecklist}</p>;
  if (load.s === "none") return <EmptyState title={t.noneTitle}>{t.noneText}</EmptyState>;
  if (load.s === "error") return <EmptyState title={t.checklistErrorTitle} action={<Button variant="secondary" onClick={() => setAttempt((n) => n + 1)}>{m.common.tryAgain}</Button>}>{load.message || t.checklistError}</EmptyState>;

  const { list } = load;
  return (
    <div className="space-y-3">
      <p className="text-sm text-muted" data-checklist-count>{f(t.done, { done: list.done, total: list.total })}</p>
      {problem ? <Callout tone="warn" title={t.notSaved}>{problem}</Callout> : null}
      <ul className="divide-y divide-line overflow-hidden rounded-[20px] border border-line bg-surface shadow-[var(--shadow)]">
        {list.items.map((item) => (
          <li key={item.key} className="flex items-start gap-3 px-4 py-3" data-item={item.key}>
            <input
              id={`ck-${item.key}`}
              type="checkbox"
              className="mt-1 h-4 w-4"
              checked={item.done}
              onChange={(e) => tick(load.app, item.key, e.target.checked)}
            />
            <label htmlFor={`ck-${item.key}`} className="min-w-0 flex-1">
              <span className={`block font-medium ${item.done ? "line-through opacity-70" : ""}`}>{item.label}</span>
              <span className="block text-sm text-muted">{item.detail}</span>
              {item.to_verify ? <span className="block text-sm text-muted">{t.toVerify}</span> : null}
              {item.source_url ? <a href={item.source_url} target="_blank" rel="noreferrer noopener" className="text-xs text-primary hover:underline">{t.source}</a> : null}
            </label>
          </li>
        ))}
      </ul>
    </div>
  );
}
