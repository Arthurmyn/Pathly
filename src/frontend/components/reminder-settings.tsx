"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/lib/auth/store";
import { REMINDER_DAY_OPTIONS } from "@/lib/settings";
import { getReminderSettings, saveReminderSettings, type ReminderSettings } from "@/lib/tracker-api";
import { messageOf } from "@/lib/use-applications";
import { Toggle } from "./form-controls";
import { Button } from "./ui";

/** E-mail reminders before a verified date: switch and intervals, saved on the server (the daily job reads them). */
export function ReminderSettingsSection() {
  const auth = useAuth();
  const token = auth.session?.token ?? null;
  const [attempt, setAttempt] = useState(0);
  const key = `${attempt}#${token ?? ""}`;
  const [answer, setAnswer] = useState<{ key: string; value: ReminderSettings } | { key: string; error: string } | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    getReminderSettings(token, undefined, controller.signal).then(
      (value) => !controller.signal.aborted && setAnswer({ key, value }),
      (e) => !controller.signal.aborted && setAnswer({ key, error: messageOf(e, "Your reminder settings could not be loaded.") }),
    );
    return () => controller.abort();
  }, [token, key]);

  if (!token) return <p className="text-sm text-muted">Sign in to set e-mail reminders.</p>;
  if (answer?.key !== key) return <p className="text-sm text-muted" role="status">Loading reminder settings…</p>;
  if ("error" in answer) {
    return (
      <div className="text-sm">
        <p className="text-danger">{answer.error}</p>
        <Button variant="secondary" onClick={() => setAttempt((n) => n + 1)}>Try again</Button>
      </div>
    );
  }
  const settings = answer.value;

  async function save(next: { email_enabled: boolean; offsets_days: number[] }) {
    if (!token || saving) return;
    setSaving(true);
    setProblem(null);
    try {
      const saved = await saveReminderSettings(next, token);
      setAnswer({ key, value: saved });
    } catch (e) {
      setProblem(messageOf(e, "The reminder settings could not be saved."));
    } finally {
      setSaving(false);
    }
  }

  const days = settings.offsets_days;
  return (
    <div data-reminder-settings>
      <Toggle
        label="Email reminders before a deadline"
        description="Sent only for verified deadlines and task dates. Saved on your account."
        checked={settings.email_enabled}
        onChange={(v) => save({ email_enabled: v, offsets_days: days })}
      />
      {settings.email_enabled ? (
        <div className="mb-3 rounded-2xl bg-surface-2 p-4">
          <p className="text-sm font-medium">Remind me this many days before the date</p>
          <div className="mt-2 flex flex-wrap gap-2" role="group" aria-label="Reminder days">
            {Array.from(new Set([...REMINDER_DAY_OPTIONS, ...days])).sort((a, b) => b - a).map((d) => {
              const on = days.includes(d);
              return (
                <button
                  key={d}
                  type="button"
                  aria-pressed={on}
                  disabled={saving || (on && days.length === 1)}
                  onClick={() => save({ email_enabled: true, offsets_days: on ? days.filter((x) => x !== d) : [...days, d] })}
                  className={`press min-h-9 rounded-full border px-4 text-sm font-medium disabled:opacity-60 ${on ? "border-primary bg-primary text-[var(--primary-fg)]" : "border-line bg-surface"}`}
                >
                  {d === 1 ? "1 day" : `${d} days`}
                </button>
              );
            })}
          </div>
          {!settings.saved ? <p className="mt-2 text-xs text-muted">These are the defaults until you change them.</p> : null}
        </div>
      ) : null}
      {problem ? <p role="alert" className="text-sm text-danger">{problem}</p> : null}
    </div>
  );
}
