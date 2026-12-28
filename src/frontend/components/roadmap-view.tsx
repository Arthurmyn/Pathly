"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { ApiError } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { daysBetween, formatDate } from "@/lib/dates";
import { completeness } from "@/lib/profile-fields";
import { fetchPlans, setTaskDone, type Plan, type PlanTask, type Recomputation } from "@/lib/roadmap-api";
import { useAppState } from "./app-state";
import { IconChevron } from "./icons";
import { PillTabs } from "./pill-tabs";
import { Button, Callout, EmptyState, LinkButton, PageHeader, Tag } from "./ui";

/** Round checkbox with a tick that draws itself. The motion is switched off for reduced-motion users in CSS. */
function TaskCheck({ id, checked, disabled, label, onChange }: { id: string; checked: boolean; disabled?: boolean; label: string; onChange: () => void }) {
  return (
    <button
      id={id}
      type="button"
      role="checkbox"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      onClick={onChange}
      className="task-check mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full border-2 border-strong bg-surface disabled:cursor-not-allowed disabled:opacity-50"
    >
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--primary-fg)" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path className="task-tick" d="m5 12.5 4.5 4.5L19 7.5" />
      </svg>
    </button>
  );
}

function TaskRow({ task, slug, today, flash, leaving, busy, onToggle }: { task: PlanTask; slug: string; today: string; flash: boolean; leaving: boolean; busy: boolean; onToggle: () => void }) {
  const blocked = task.blockedBy.length > 0 && !task.done;
  const overdue = !task.done && task.dueDate !== null && task.dueDate < today;
  const id = `rm-${slug}-${task.id}`;
  return (
    <li data-task={task.key ?? task.id} data-done={task.done} className={`rounded-2xl border border-line bg-surface p-4 transition-opacity duration-200 ${task.done ? "opacity-70" : ""} ${flash ? "task-flash" : ""} ${leaving ? "task-leave" : ""}`}>
      <div className="flex items-start gap-3">
        <TaskCheck id={id} checked={task.done} disabled={blocked || busy || (task.kept && task.done)} label={task.title} onChange={onToggle} />
        <div className="min-w-0 flex-1">
          <p className={`font-medium ${task.done ? "line-through" : ""}`}>{task.title}</p>
          <p className="mt-0.5 text-sm text-muted">{task.reason}</p>
          <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted">
            <span>{task.dueDate ? `${formatDate(task.dueDate)}${task.asap ? " · as soon as possible" : ""}` : "Date after the deadline is verified"}</span>
            {overdue ? <span className="font-medium text-danger">Overdue by {daysBetween(task.dueDate!, today)} day(s)</span> : null}
            {task.kept ? <span>Done earlier; the current plan no longer asks for it</span> : null}
          </p>
          {blocked ? <p className="mt-1 text-xs text-muted">Locked until: {task.blockedBy.join(", ")}</p> : null}
        </div>
        <Tag>{task.type === "verify" ? "Verify data" : task.type === "submit" ? "Submit officially" : "Action"}</Tag>
      </div>
    </li>
  );
}

type Load = { s: "loading" } | { s: "error"; message: string } | { s: "ready"; plans: Plan[] };

function messageOf(e: unknown, fallback: string): string {
  return e instanceof ApiError ? e.message : fallback;
}

/** Roadmap tasks, one block per application, from the API, plus general tasks that belong to no programme. */
export function RoadmapView() {
  const { today, profile } = useAppState();
  const auth = useAuth();
  const token = auth.session?.token ?? null;
  const [show, setShow] = useState<"todo" | "all">("todo");
  const [attempt, setAttempt] = useState(0);
  const [answer, setAnswer] = useState<{ key: string; load: Load } | null>(null);
  const [busy, setBusy] = useState<number | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ name: string; change: Recomputation } | null>(null);
  // A task just ticked: its circle fills blue, it stays for a moment, then leaves the "To do" list.
  const [just, setJust] = useState<{ key: string; leaving: boolean } | null>(null);
  const timers = useRef<number[]>([]);
  const key = `${attempt}#${token ?? ""}`;

  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    fetchPlans(token, undefined, controller.signal).then(
      (plans) => !controller.signal.aborted && setAnswer({ key, load: { s: "ready", plans } }),
      (e) => !controller.signal.aborted && setAnswer({ key, load: { s: "error", message: messageOf(e, "The roadmap could not be loaded.") } }),
    );
    return () => controller.abort();
  }, [token, key]);

  const load: Load = answer?.key === key ? answer.load : { s: "loading" };
  const plans = load.s === "ready" ? load.plans : [];

  const replace = (plan: Plan) =>
    setAnswer((a) => (a && a.load.s === "ready" ? { key: a.key, load: { s: "ready", plans: a.load.plans.map((p) => (p.applicationId === plan.applicationId ? plan : p)) } } : a));

  async function toggle(plan: Plan, task: PlanTask) {
    if (!token || busy !== null) return;
    setBusy(task.id);
    setProblem(null);
    try {
      const { plan: next, change } = await setTaskDone(plan, task.id, !task.done, token);
      replace(next);
      setNotice(change ? { name: plan.name, change } : null);
      timers.current.forEach((t) => window.clearTimeout(t));
      timers.current = [];
      if (!task.done) {
        const k = `${plan.applicationId}-${task.key ?? task.id}`;
        setJust({ key: k, leaving: false });
        timers.current.push(window.setTimeout(() => setJust({ key: k, leaving: true }), 700), window.setTimeout(() => setJust(null), 1000));
      } else setJust(null);
    } catch (e) {
      setProblem(messageOf(e, "The task could not be saved."));
      // a newer version of the plan exists: read it again
      if (e instanceof ApiError && e.status === 409) setAttempt((n) => n + 1);
    } finally {
      setBusy(null);
    }
  }

  const prof = completeness(profile);
  const profileDone = prof.percent === 100;
  const totalTasks = plans.reduce((n, p) => n + p.tasks.length, 0);
  const openTasks = plans.reduce((n, p) => n + p.tasks.filter((t) => !t.done).length, 0) + (profileDone ? 0 : 1);
  const showGeneral = show === "all" || !profileDone;

  if (auth.status === "loading") return <p className="text-sm text-muted" role="status">Loading…</p>;
  if (!token) return <Callout>Sign in to see your roadmap.</Callout>;

  return (
    <div>
      <PageHeader title="Roadmap" subtitle="Your tasks by programme, in order. Dates are counted back from each verified deadline." actions={<LinkButton href="/app/applications" variant="secondary">Applications</LinkButton>} />
      {load.s === "loading" ? <p className="text-sm text-muted" role="status" aria-busy="true">Loading your roadmap…</p> : null}
      {load.s === "error" ? (
        <EmptyState title="The roadmap could not be loaded" action={<Button variant="secondary" onClick={() => setAttempt((n) => n + 1)}>Try again</Button>}>{load.message}</EmptyState>
      ) : null}
      {load.s === "ready" && plans.length === 0 && profileDone ? (
        <EmptyState title="No roadmap yet" action={<LinkButton href="/programs">Browse programmes</LinkButton>}>Add a programme to your applications and its tasks appear here.</EmptyState>
      ) : null}
      {load.s === "ready" && !(plans.length === 0 && profileDone) ? (
        <>
          {problem ? <div className="mb-4"><Callout tone="warn" title="Not saved">{problem}</Callout></div> : null}
          {notice ? (
            <div className="mb-4" data-recomputed>
              <Callout title={`Plan updated for ${notice.name}`}>
                The roadmap was recomputed (version {notice.change.from} → {notice.change.to}). Tasks you finished stay done.
                {notice.change.added.length ? ` New: ${notice.change.added.join("; ")}.` : ""}
                {notice.change.removed.length ? ` No longer needed: ${notice.change.removed.join("; ")}.` : ""}
                {!notice.change.added.length && !notice.change.removed.length ? " The tasks are the same; their dates or order changed." : ""}
              </Callout>
            </div>
          ) : null}
          <PillTabs controls={false} label="Roadmap filter" value={show} onChange={setShow} tabs={[{ id: "todo", label: "To do", count: openTasks }, { id: "all", label: "All tasks", count: totalTasks + 1 }]} />
          <div className="mt-5 space-y-5">
            {showGeneral ? (
              <section aria-labelledby="rm-general" className="rounded-[20px] border border-line bg-surface p-5 shadow-[var(--shadow)]">
                <h2 id="rm-general" className="font-semibold">General</h2>
                <p className="text-sm text-muted">Tasks that do not belong to one programme.</p>
                <ul className="mt-3 space-y-2">
                  <li className="rounded-2xl border border-line p-4">
                    <div className="flex items-start gap-3">
                      <TaskCheck id="rm-profile" checked={profileDone} disabled label="Complete your profile" onChange={() => {}} />
                      <div className="min-w-0 flex-1">
                        <p className={`font-medium ${profileDone ? "line-through" : ""}`}>Complete your profile</p>
                        <p className="mt-1 text-sm text-muted">{prof.filled} of {prof.total} fields filled. This task completes itself when the profile is full. <Link href="/app/profile" className="text-primary underline underline-offset-2">Open profile</Link></p>
                      </div>
                    </div>
                  </li>
                </ul>
              </section>
            ) : null}

            {plans.map((p) => {
              const doneN = p.tasks.filter((t) => t.done).length;
              const flashKey = (t: PlanTask) => `${p.applicationId}-${t.key ?? t.id}`;
              // A task just ticked stays visible for the length of its animation before it leaves the "To do" list.
              const rows = show === "todo" ? p.tasks.filter((t) => !t.done || just?.key === flashKey(t)) : p.tasks;
              if (show === "todo" && rows.length === 0) return null;
              const pct = p.tasks.length ? (doneN / p.tasks.length) * 100 : 0;
              return (
                <details key={p.applicationId} open className="group rounded-[20px] border border-line bg-surface shadow-[var(--shadow)]">
                  <summary className="flex cursor-pointer list-none items-center gap-3 p-5 [&::-webkit-details-marker]:hidden">
                    <span className="text-muted transition-transform duration-150 group-open:rotate-90"><IconChevron size={16} /></span>
                    <div className="min-w-0 flex-1">
                      <h2 className="font-semibold">{p.name}</h2>
                      <p className="text-sm text-muted">{p.deadline ? `Deadline ${formatDate(p.deadline)}` : "Deadline not verified"} · {doneN} of {p.tasks.length} tasks · plan version {p.version}</p>
                    </div>
                    <div className="hidden w-32 sm:block" role="progressbar" aria-label={`${p.name} progress`} aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100}>
                      <div className="h-2 overflow-hidden rounded-full bg-surface-2"><div className="h-full rounded-full bg-primary transition-[width] duration-300" style={{ width: `${pct}%` }} /></div>
                    </div>
                  </summary>
                  <ul className="space-y-2 px-5 pb-5">
                    {rows.map((t) => (
                      <TaskRow key={t.id} task={t} slug={p.slug} today={today} busy={busy !== null} flash={just?.key === flashKey(t)} leaving={just?.key === flashKey(t) && just.leaving && show === "todo"} onToggle={() => toggle(p, t)} />
                    ))}
                    {rows.length === 0 ? <li className="text-sm text-muted">Everything is done here. Submit on the official website.</li> : null}
                  </ul>
                  <div className="border-t border-line px-5 py-3 text-sm"><Link href={`/app/applications/${p.slug}`} className="font-medium text-primary hover:underline">Open application</Link></div>
                </details>
              );
            })}
          </div>
        </>
      ) : null}
    </div>
  );
}
