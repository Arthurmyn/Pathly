"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { ApiError } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { daysBetween } from "@/lib/dates";
import { useI18n } from "@/lib/i18n/store";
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
  const { m, f, p, date } = useI18n();
  const r = m.roadmap;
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
            <span>{task.dueDate ? `${date(task.dueDate)}${task.asap ? r.asap : ""}` : r.noDate}</span>
            {overdue ? <span className="font-medium text-danger">{p(daysBetween(task.dueDate!, today), r.overdue)}</span> : null}
            {task.kept ? <span>{r.kept}</span> : null}
          </p>
          {blocked ? <p className="mt-1 text-xs text-muted">{f(r.locked, { tasks: task.blockedBy.join(", ") })}</p> : null}
        </div>
        <Tag>{task.type === "verify" ? r.type.verify : task.type === "submit" ? r.type.submit : r.type.action}</Tag>
      </div>
    </li>
  );
}

type Load = { s: "loading" } | { s: "error"; message: string | null } | { s: "ready"; plans: Plan[] };

/** The API's own message, or null for a failure in the page (the caller shows its own text). */
function messageOf(e: unknown): string | null {
  return e instanceof ApiError ? e.message : null;
}

/** Roadmap tasks, one block per application, from the API, plus general tasks that belong to no programme. */
export function RoadmapView() {
  const { today, profile } = useAppState();
  const t = useI18n();
  const r = t.m.roadmap;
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
      (e) => !controller.signal.aborted && setAnswer({ key, load: { s: "error", message: messageOf(e) } }),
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
      timers.current.forEach((id) => window.clearTimeout(id));
      timers.current = [];
      if (!task.done) {
        const k = `${plan.applicationId}-${task.key ?? task.id}`;
        setJust({ key: k, leaving: false });
        timers.current.push(window.setTimeout(() => setJust({ key: k, leaving: true }), 700), window.setTimeout(() => setJust(null), 1000));
      } else setJust(null);
    } catch (e) {
      setProblem(messageOf(e) ?? r.saveError);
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

  if (auth.status === "loading") return <p className="text-sm text-muted" role="status">{t.m.common.loading}</p>;
  if (!token) return <Callout>{r.signIn}</Callout>;

  return (
    <div>
      <PageHeader title={r.title} subtitle={r.subtitle} actions={<LinkButton href="/app/applications" variant="secondary">{r.applications}</LinkButton>} />
      {load.s === "loading" ? <p className="text-sm text-muted" role="status" aria-busy="true">{r.loading}</p> : null}
      {load.s === "error" ? (
        <EmptyState title={r.loadErrorTitle} action={<Button variant="secondary" onClick={() => setAttempt((n) => n + 1)}>{t.m.common.tryAgain}</Button>}>{load.message ?? r.loadError}</EmptyState>
      ) : null}
      {load.s === "ready" && plans.length === 0 && profileDone ? (
        <EmptyState title={r.empty} action={<LinkButton href="/programs">{r.browse}</LinkButton>}>{r.emptyText}</EmptyState>
      ) : null}
      {load.s === "ready" && !(plans.length === 0 && profileDone) ? (
        <>
          {problem ? <div className="mb-4"><Callout tone="warn" title={r.notSaved}>{problem}</Callout></div> : null}
          {notice ? (
            <div className="mb-4" data-recomputed>
              <Callout title={t.f(r.updated, { name: notice.name })}>
                {t.f(r.recomputed, { from: notice.change.from, to: notice.change.to })}
                {notice.change.added.length ? t.f(r.newTasks, { tasks: notice.change.added.join("; ") }) : ""}
                {notice.change.removed.length ? t.f(r.removed, { tasks: notice.change.removed.join("; ") }) : ""}
                {!notice.change.added.length && !notice.change.removed.length ? r.same : ""}
              </Callout>
            </div>
          ) : null}
          <PillTabs controls={false} label={r.filter} value={show} onChange={setShow} tabs={[{ id: "todo", label: r.todo, count: openTasks }, { id: "all", label: r.all, count: totalTasks + 1 }]} />
          <div className="mt-5 space-y-5">
            {showGeneral ? (
              <section aria-labelledby="rm-general" className="rounded-[20px] border border-line bg-surface p-5 shadow-[var(--shadow)]">
                <h2 id="rm-general" className="font-semibold">{r.general}</h2>
                <p className="text-sm text-muted">{r.generalText}</p>
                <ul className="mt-3 space-y-2">
                  <li className="rounded-2xl border border-line p-4">
                    <div className="flex items-start gap-3">
                      <TaskCheck id="rm-profile" checked={profileDone} disabled label={r.completeProfile} onChange={() => {}} />
                      <div className="min-w-0 flex-1">
                        <p className={`font-medium ${profileDone ? "line-through" : ""}`}>{r.completeProfile}</p>
                        <p className="mt-1 text-sm text-muted">{t.f(r.profileText, { filled: prof.filled, total: prof.total })} <Link href="/app/profile" className="text-primary underline underline-offset-2">{r.openProfile}</Link></p>
                      </div>
                    </div>
                  </li>
                </ul>
              </section>
            ) : null}

            {plans.map((p) => {
              const doneN = p.tasks.filter((x) => x.done).length;
              const flashKey = (x: PlanTask) => `${p.applicationId}-${x.key ?? x.id}`;
              // A task just ticked stays visible for the length of its animation before it leaves the "To do" list.
              const rows = show === "todo" ? p.tasks.filter((x) => !x.done || just?.key === flashKey(x)) : p.tasks;
              if (show === "todo" && rows.length === 0) return null;
              const pct = p.tasks.length ? (doneN / p.tasks.length) * 100 : 0;
              return (
                <details key={p.applicationId} open className="group rounded-[20px] border border-line bg-surface shadow-[var(--shadow)]">
                  <summary className="flex cursor-pointer list-none items-center gap-3 p-5 [&::-webkit-details-marker]:hidden">
                    <span className="text-muted transition-transform duration-150 group-open:rotate-90"><IconChevron size={16} /></span>
                    <div className="min-w-0 flex-1">
                      <h2 className="font-semibold">{p.name}</h2>
                      <p className="text-sm text-muted">{p.deadline ? t.f(r.deadline, { date: t.date(p.deadline) }) : r.deadlineNotVerified} · {t.f(r.tasksOf, { done: doneN, total: p.tasks.length })} · {t.f(r.version, { n: p.version })}</p>
                    </div>
                    <div className="hidden w-32 sm:block" role="progressbar" aria-label={t.f(r.progress, { name: p.name })} aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100}>
                      <div className="h-2 overflow-hidden rounded-full bg-surface-2"><div className="h-full rounded-full bg-primary transition-[width] duration-300" style={{ width: `${pct}%` }} /></div>
                    </div>
                  </summary>
                  <ul className="space-y-2 px-5 pb-5">
                    {rows.map((x) => (
                      <TaskRow key={x.id} task={x} slug={p.slug} today={today} busy={busy !== null} flash={just?.key === flashKey(x)} leaving={just?.key === flashKey(x) && just.leaving && show === "todo"} onToggle={() => toggle(p, x)} />
                    ))}
                    {rows.length === 0 ? <li className="text-sm text-muted">{r.allDone}</li> : null}
                  </ul>
                  <div className="border-t border-line px-5 py-3 text-sm"><Link href={`/app/applications/${p.slug}`} className="font-medium text-primary hover:underline">{r.openApplication}</Link></div>
                </details>
              );
            })}
          </div>
        </>
      ) : null}
    </div>
  );
}
