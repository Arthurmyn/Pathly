"use client";

import { useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";
import { programs } from "@/lib/catalogue";
import { useI18n } from "@/lib/i18n/store";
import { useSettingsQuery } from "@/lib/search-store";
import { REMINDER_DAY_OPTIONS } from "@/lib/settings";
import type { DegreeLevel } from "@/lib/types";
import { useAppState } from "./app-state";
import { DemoControls } from "./demo-controls";
import { Section, SelectField, TextField, Toggle, inputClass } from "./form-controls";
import { LanguageSwitcher } from "./language-switcher";
import { Button, PageHeader } from "./ui";

const FIELDS = Array.from(new Set(programs.map((p) => p.field))).sort();
const LANGS = Array.from(new Set(programs.map((p) => p.language)));
const LEVELS: DegreeLevel[] = ["bachelor", "master", "phd"];

/** Demo tools only appear outside production. Set NEXT_PUBLIC_DEMO_MODE=false to hide them. */
const DEMO_MODE = process.env.NEXT_PUBLIC_DEMO_MODE !== "false";

type SectionId = "account" | "language" | "notifications" | "study" | "privacy" | "developer";
const NAV: SectionId[] = ["account", "language", "notifications", "study", "privacy", ...(DEMO_MODE ? ["developer" as const] : [])];

const KEYWORDS: Record<SectionId, string[]> = {
  account: ["account", "name", "email", "profile"],
  language: ["language", "interface", "english", "russian", "kazakh", "en", "ru", "kz"],
  notifications: ["notification", "notifications", "reminder", "reminders", "deadline", "email", "roadmap", "requirement", "days", "bell"],
  study: ["study", "study preferences", "preferences", "degree", "field", "language", "highlight"],
  privacy: ["privacy", "data", "export", "delete", "account", "download"],
  developer: ["developer", "demo", "date", "reset", "test data"],
};

/** Chips for picking several values from a short list. */
function MultiChips({ label, options, value, onChange }: { label: string; options: { value: string; label: string }[]; value: string[]; onChange: (v: string[]) => void }) {
  return (
    <div>
      <p className="text-sm font-medium">{label}</p>
      <div className="mt-2 flex flex-wrap gap-2" role="group" aria-label={label}>
        {options.map((o) => {
          const on = value.includes(o.value);
          return (
            <button
              key={o.value}
              type="button"
              aria-pressed={on}
              onClick={() => onChange(on ? value.filter((x) => x !== o.value) : [...value, o.value])}
              className={`press rounded-full border px-3.5 py-1.5 text-sm font-medium transition-colors ${on ? "border-primary bg-primary-soft text-primary" : "border-line bg-surface hover:bg-surface-2"}`}
            >
              {o.label}
            </button>
          );
        })}
      </div>
    </div>
  );
}

function Anchor({ id, show = true, children }: { id: string; show?: boolean; children: ReactNode }) {
  return show ? <div id={id} className="scroll-mt-6">{children}</div> : null;
}

export function SettingsPanel() {
  const { settings, updateSettings, resetDemo, ready, role, profile, account, signOut } = useAppState();
  const router = useRouter();
  const [confirm, setConfirm] = useState(false);
  const [typed, setTyped] = useState("");
  const [exported, setExported] = useState(false);
  const { m, f, p } = useI18n();
  const t = m.settings;
  const query = useSettingsQuery().trim().toLowerCase();
  // The English keywords always match; the section name matches in the chosen language too.
  const visible = (id: SectionId) => !query || KEYWORDS[id].some((k) => k.includes(query)) || t.nav[id].toLowerCase().includes(query);
  const n = settings.notifications;
  const st = settings.study;

  function exportData() {
    const data = { exportedFrom: "Pathly demo", account: settings.account, profile, settings };
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = "pathly-my-data.json";
    a.click();
    URL.revokeObjectURL(url);
    setExported(true);
  }

  if (!ready) return <div className="min-h-[60vh]" aria-busy="true" />;

  return (
    <div>
      <PageHeader title={t.title} subtitle={t.subtitle} />
      <div className="grid gap-6 lg:grid-cols-[13rem_1fr] lg:items-start">
        <nav aria-label={t.sections} className="flex gap-1 overflow-x-auto lg:sticky lg:top-6 lg:flex-col">
          {NAV.filter((id) => visible(id)).map((id) => (
            <a key={id} href={`#${id}`} className="whitespace-nowrap rounded-full px-4 py-2 text-sm font-medium text-ink hover:bg-surface-2">{t.nav[id]}</a>
          ))}
        </nav>

        <div className="max-w-3xl space-y-5">
          {NAV.every((id) => !visible(id)) ? <p className="rounded-2xl border border-dashed border-line px-4 py-8 text-center text-sm text-muted">{f(t.noMatch, { query })}</p> : null}

          <Anchor id="account" show={visible("account")}>
            <Section title={t.nav.account} description={role === "guest" ? t.guest : f(t.signedIn, { email: account?.email ?? role, role: role === "admin" ? t.administrator : t.applicant })}>
              <div className="grid gap-4 sm:grid-cols-2">
                <TextField label={t.name} value={settings.account.name || null} placeholder={t.namePlaceholder} onChange={(v) => updateSettings("account", { name: v ?? "" })} />
                <TextField label={t.email} value={settings.account.email || null} placeholder="you@example.com" onChange={(v) => updateSettings("account", { email: v ?? "" })} />
              </div>
            </Section>
          </Anchor>

          <Anchor id="language" show={visible("language")}>
            <Section title={t.nav.language} description={t.languageText}>
              <LanguageSwitcher />
            </Section>
          </Anchor>

          <Anchor id="notifications" show={visible("notifications")}>
            <Section title={t.nav.notifications}>
              <Toggle label={t.emailReminders} description={t.emailRemindersText} checked={n.emailReminders} onChange={(v) => updateSettings("notifications", { emailReminders: v })} />
              {n.emailReminders ? (
                <div className="mb-3 rounded-2xl bg-surface-2 p-4">
                  <MultiChips
                    label={t.remindDays}
                    options={REMINDER_DAY_OPTIONS.map((d) => ({ value: String(d), label: p(d, t.days) }))}
                    value={n.reminderDays.map(String)}
                    onChange={(v) => updateSettings("notifications", { reminderDays: v.map(Number).sort((a, b) => b - a) })}
                  />
                </div>
              ) : null}
              <div className="divide-y divide-line border-t border-line">
                <Toggle label={t.inApp} description={t.inAppText} checked={n.inApp} onChange={(v) => updateSettings("notifications", { inApp: v })} />
                <Toggle label={t.updates} description={t.updatesText} checked={n.requirementUpdates} onChange={(v) => updateSettings("notifications", { requirementUpdates: v })} />
                <Toggle label={t.reminders} description={t.remindersText} checked={n.roadmapReminders} onChange={(v) => updateSettings("notifications", { roadmapReminders: v })} />
              </div>
            </Section>
          </Anchor>

          <Anchor id="study" show={visible("study")}>
            <Section title={t.nav.study} description={t.studyText}>
              <div className="space-y-5">
                <MultiChips label={t.levels} options={LEVELS.map((l) => ({ value: l, label: m.level[l] }))} value={st.levels} onChange={(v) => updateSettings("study", { levels: v as DegreeLevel[] })} />
                <MultiChips label={t.fields} options={FIELDS.map((f) => ({ value: f, label: f }))} value={st.fields} onChange={(v) => updateSettings("study", { fields: v })} />
                <div className="max-w-xs">
                  <SelectField label={t.teaching} value={st.teachingLanguage} placeholder={t.any} options={LANGS.map((l) => ({ value: l, label: l }))} onChange={(v) => updateSettings("study", { teachingLanguage: v })} />
                </div>
              </div>
            </Section>
          </Anchor>

          <Anchor id="privacy" show={visible("privacy")}>
            <Section title={t.nav.privacy}>
              <div className="space-y-5 text-sm">
                <div>
                  <h3 className="font-medium">{t.howUsed}</h3>
                  <p className="mt-1 text-muted">{t.howUsedText} <a href="/privacy" className="underline">{t.privacyPage}</a>.</p>
                </div>
                <div>
                  <h3 className="font-medium">{t.export}</h3>
                  <p className="mt-1 text-muted">{t.exportText}</p>
                  <div className="mt-2 flex items-center gap-3">
                    <Button variant="secondary" onClick={exportData}>{t.export}</Button>
                    {exported ? <span className="text-success" role="status">{t.downloaded}</span> : null}
                  </div>
                </div>
                <div className="rounded-2xl border border-danger/40 p-4">
                  <h3 className="font-medium text-danger">{t.delete}</h3>
                  <p className="mt-1 text-muted">{t.deleteText}</p>
                  {!confirm ? (
                    <div className="mt-3"><Button variant="secondary" onClick={() => setConfirm(true)}>{t.delete}</Button></div>
                  ) : (
                    <div role="alertdialog" aria-labelledby="del-title" className="slide-down mt-3 rounded-xl border border-line bg-surface p-4">
                      <p id="del-title" className="font-medium">{t.deleteConfirm}</p>
                      <ul className="mt-1 list-disc pl-5 text-muted">
                        <li>{t.deleteProfile}</li>
                        <li>{t.deleteShortlist}</li>
                      </ul>
                      <label className="mt-3 block font-medium">
                        {t.typeDelete}
                        <input value={typed} onChange={(e) => setTyped(e.target.value)} className={inputClass} autoComplete="off" />
                      </label>
                      <div className="mt-3 flex gap-2">
                        <Button disabled={typed !== "DELETE"} onClick={() => { resetDemo(); signOut(); router.push("/"); }}>{t.yesDelete}</Button>
                        <Button variant="ghost" onClick={() => { setConfirm(false); setTyped(""); }}>{m.common.cancel}</Button>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </Section>
          </Anchor>

          {DEMO_MODE ? (
            <Anchor id="developer" show={visible("developer")}>
              <DemoControls />
            </Anchor>
          ) : null}
        </div>
      </div>
    </div>
  );
}
