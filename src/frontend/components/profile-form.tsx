"use client";

import Link from "next/link";
import { useState, type ReactNode } from "react";
import { api } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { allCountries } from "@/lib/countries";
import { specialities } from "@/lib/specialities";
import { EXAMS, effectiveTarget, examsFor, type ExamMeta } from "@/lib/exams";
import { intakeOptions } from "@/lib/intake";
import { fromApiProfile, toApiProfile } from "@/lib/profile-api";
import { completeness, GPA_SCALES, profileFields } from "@/lib/profile-fields";
import { useI18n } from "@/lib/i18n/store";
import { profileErrorText } from "@/lib/profile-messages";
import type { ExamState, IeltsSections, LanguageTest, Profile, WorkField } from "@/lib/types";
import { EMPTY_PROFILE, useAppState, useServerProfile } from "./app-state";
import { Combobox, CompleteBadge, Field, MultiSelect, NumberField, Pills, Select, SelectField, Section, TextField } from "./form-controls";
import { ProgressRing } from "./rail";
import { Button, Card, CardLabel, LinkButton, PageHeader } from "./ui";

const COUNTRIES = allCountries();
const OTHER = "__other";
const SPECIALITY_OPTIONS = specialities.map((s) => ({ value: s.nameRu, label: `${s.code} ${s.nameRu}`, hint: s.examples.join(", ") }));
const SECTION_NAMES: (keyof IeltsSections)[] = ["listening", "reading", "writing", "speaking"];

const DEGREES = ["high_school", "bachelor", "master"] as const;

type Level = "bachelor" | "master" | "phd";
const TARGETS_BY_DEGREE: { [k: string]: Level[] } = {
  high_school: ["bachelor"],
  bachelor: ["master", "phd"],
  master: ["master", "phd"],
};
const ALL_TARGETS: Level[] = ["bachelor", "master", "phd"];

const WORK_FIELD = ["same", "related", "other"] as const;

/** IELTS overall band: the mean of the four sections, rounded to the nearest half band. */
function ieltsOverall(s: IeltsSections): number | null {
  const v = Object.values(s);
  if (v.some((x) => x == null)) return null;
  const mean = (v as number[]).reduce((a, b) => a + b, 0) / 4;
  return Math.round(mean * 2) / 2;
}

function sameProfile(a: Profile, b: Profile) {
  return JSON.stringify(a) === JSON.stringify(b);
}

/** Shown while the profile is loading from the API, or when it could not be loaded. */
export function ProfileLoadGate({ children }: { children: ReactNode }) {
  const { ready } = useAppState();
  const tr = useI18n();
  const load = useServerProfile();
  if (load.status === "error") {
    return (
      <Card className="mx-auto max-w-lg">
        <h1 className="text-lg font-semibold">{tr.m.profile.loadError}</h1>
        <p className="mt-2 text-sm text-muted" role="alert">{profileErrorText(load.error, "load", tr)}</p>
        <div className="mt-4"><Button onClick={load.retry}>{tr.m.common.tryAgain}</Button></div>
      </Card>
    );
  }
  if (!ready || load.status !== "loaded") {
    return <div className="min-h-[60vh] text-sm text-muted" role="status" aria-busy="true"><h1 className="sr-only">{tr.m.nav.profile}</h1>{tr.m.profile.loading}</div>;
  }
  return <>{children}</>;
}

export function ProfileForm() {
  const { profile } = useAppState();
  // The editor starts from the profile stored by the API (DIP-59).
  return (
    <ProfileLoadGate>
      <ProfileEditor saved={profile} />
    </ProfileLoadGate>
  );
}

function ProfileEditor({ saved }: { saved: Profile }) {
  const { setServerProfile, today } = useAppState();
  const tr = useI18n();
  const { m } = tr;
  const pm = m.profile;
  const token = useAuth().session?.token ?? null;
  const [draft, setDraft] = useState<Profile>(saved);
  const [justSaved, setJustSaved] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const dirty = !sameProfile(draft, saved);

  const set = (patch: Partial<Profile>) => {
    setJustSaved(false);
    setError(null);
    setDraft((d) => ({ ...d, ...patch }));
  };
  const lang = draft.language;
  const isSchool = draft.currentDegree === "high_school";
  const fields = profileFields(draft);
  const { percent } = completeness(draft);
  const groupStat = (keys: string[]) => {
    const f = fields.filter((x) => keys.includes(x.key));
    return { filled: f.filter((x) => x.value != null).length, total: f.length };
  };
  const stat = {
    education: groupStat(["degree", "programme", "gpa", "speciality"]),
    goals: groupStat(["target", "targetField", "intake", "country"]),
    language: groupStat(["language"]),
    exams: groupStat(["exams"]),
    budget: groupStat(["budget", "funding"]),
    work: groupStat(["work"]),
    docs: groupStat(["documents"]),
  };

  const intakes = intakeOptions(today);
  if (draft.intake && !intakes.includes(draft.intake)) intakes.unshift(draft.intake);

  function changeDegree(v: string | null) {
    const deg = v as Profile["currentDegree"];
    const allowed = deg ? TARGETS_BY_DEGREE[deg] : ALL_TARGETS;
    const keep = draft.targetLevel && allowed.includes(draft.targetLevel);
    const only = deg === "high_school" ? ("bachelor" as const) : null;
    set({ currentDegree: deg, targetLevel: keep ? draft.targetLevel : only });
  }

  function changeScale(v: string | null) {
    const scale = Number(v ?? 4);
    // A GPA above the new scale cannot be on it; ask for it again rather than convert it.
    set({ gpaScale: scale, gpa: draft.gpa != null && draft.gpa > scale ? null : draft.gpa });
  }

  function changeTarget(v: string | null) {
    set({ targetLevel: v as Profile["targetLevel"] });
  }

  function patchTest(t: "ielts" | "toefl", patch: Partial<LanguageTest>) {
    set({ language: { ...lang, [t]: { ...lang[t], ...patch } } });
  }
  function setTest(t: "ielts" | "toefl", state: "none" | "planned" | "taken") {
    if (state === "none") patchTest(t, { score: null, planned: false, taken: false, sections: { listening: null, reading: null, writing: null, speaking: null } });
    else if (state === "planned") patchTest(t, { planned: true, taken: false, score: null });
    else patchTest(t, { planned: false, taken: true });
  }
  const testState = (t: "ielts" | "toefl") => (lang[t].planned ? "planned" : lang[t].taken || lang[t].score != null ? "taken" : "none");

  function setSection(name: keyof IeltsSections, v: number | null) {
    const sections = { ...lang.ielts.sections, [name]: v };
    const overall = ieltsOverall(sections);
    patchTest("ielts", { sections, score: overall ?? lang.ielts.score });
  }

  function setExam(name: string, state: ExamState | "none", score?: number | null) {
    const rest = draft.exams.filter((e) => e.name !== name);
    const prev = draft.exams.find((e) => e.name === name);
    set({ exams: state === "none" ? rest : [...rest, { name, state, score: state === "passed" ? (score !== undefined ? score : prev?.score ?? null) : null }] });
  }

  const relevant = examsFor(draft);
  const shownExams: ExamMeta[] = [
    ...relevant,
    ...draft.exams.filter((e) => !relevant.some((r) => r.name === e.name)).map((e) => EXAMS.find((x) => x.name === e.name) ?? { name: e.name, levels: [] }),
  ];
  const addable = EXAMS.filter((e) => !shownExams.some((s) => s.name === e.name));
  const [adding, setAdding] = useState(false);
  const [pick, setPick] = useState<string | null>(null);
  const [custom, setCustom] = useState("");
  function addExam() {
    const name = pick === OTHER ? custom.trim() : pick;
    if (!name) return;
    setExam(name, "planned");
    setAdding(false); setPick(null); setCustom("");
  }
  const target = effectiveTarget(draft);
  const targetLabel = target ? m.level[target] : undefined;

  async function save() {
    if (saving) return;
    setSaving(true);
    setError(null);
    setJustSaved(false);
    try {
      // PUT replaces the whole profile and recomputes eligibility and roadmaps on the server.
      const stored = await api.request("put", "/profile", { token, body: toApiProfile(draft) });
      setServerProfile(stored, draft);
      setDraft(fromApiProfile(stored, draft));
      setJustSaved(true);
    } catch (e) {
      setError(profileErrorText(e, "save", tr));
    } finally {
      setSaving(false);
    }
  }

  const checklist = [
    { label: pm.groups.education, ...stat.education },
    { label: pm.groups.target, ...stat.goals },
    { label: pm.groups.language, ...stat.language },
    ...(stat.exams.total ? [{ label: pm.groups.exams, ...stat.exams }] : []),
    { label: pm.groups.budget, ...stat.budget },
    ...(isSchool ? [] : [{ label: pm.groups.work, ...stat.work }]),
    { label: pm.groups.documents, ...stat.docs },
  ];

  return (
    <div>
      <PageHeader
        title={pm.title}
        subtitle={pm.subtitle}
        actions={
          <>
            <Button variant="ghost" onClick={() => { setDraft(saved); setJustSaved(false); setError(null); }} disabled={!dirty || saving}>{pm.discard}</Button>
            <Button onClick={save} disabled={!dirty || saving}>{saving ? m.common.saving : pm.saveChanges}</Button>
          </>
        }
      />
      <p className="-mt-3 mb-5 min-h-5 text-sm" role="status" aria-live="polite">
        {justSaved && !dirty ? <span className="text-success">{pm.saved}</span> : dirty && !error ? <span className="text-muted">{pm.unsaved}</span> : null}
      </p>
      {error ? <p className="-mt-3 mb-5 text-sm text-danger" role="alert">{error}</p> : null}

      <div className="grid gap-5 lg:grid-cols-[1fr_20rem] lg:items-start">
        <form className="stagger space-y-5" onSubmit={(e) => { e.preventDefault(); if (dirty) void save(); }}>
          <Section title={pm.groups.education} badge={<CompleteBadge {...stat.education} />}>
            <div className="grid gap-4 sm:grid-cols-2">
              <SelectField label={pm.fields.current_degree} value={draft.currentDegree} options={DEGREES.map((d) => ({ value: d, label: pm.degree[d] }))} onChange={changeDegree} />
              {isSchool ? null : <TextField label={pm.programme} value={draft.programme} placeholder={pm.programmeHint} onChange={(v) => set({ programme: v })} />}
              <NumberField label={isSchool ? pm.schoolGpa : pm.fields.gpa} value={draft.gpa} min={0} max={draft.gpaScale} step={draft.gpaScale <= 5 ? 0.01 : 0.1} help={pm.gpaHelp} onCommit={(v) => set({ gpa: v })} />
              <SelectField label={pm.gpaScale} value={String(draft.gpaScale)} placeholder={pm.chooseScale} options={GPA_SCALES.map((s) => ({ value: String(s), label: tr.f(pm.outOf, { n: s }) }))} help={pm.scaleHelp} onChange={changeScale} />
              {isSchool ? null : <Combobox label={pm.speciality} value={draft.field} options={SPECIALITY_OPTIONS} placeholder={pm.chooseOrType} help={pm.specialityHelp} onChange={(v) => set({ field: v })} />}
            </div>
          </Section>

          <Section title={pm.groups.target} badge={<CompleteBadge {...stat.goals} />}>
            <div className="grid gap-4 sm:grid-cols-2">
              <SelectField label={pm.fields.target_level} value={draft.targetLevel} options={(draft.currentDegree ? TARGETS_BY_DEGREE[draft.currentDegree] : ALL_TARGETS).map((l) => ({ value: l, label: m.level[l] }))} onChange={changeTarget} />
              <Combobox label={pm.fields.field} value={draft.targetField} options={SPECIALITY_OPTIONS} placeholder={pm.chooseOrType} help={pm.fieldHelp} onChange={(v) => set({ targetField: v })} />
              <SelectField label={pm.fields.intake} value={draft.intake} placeholder={pm.chooseIntake} options={intakes.map((i) => ({ value: i, label: i }))} help={pm.intakeHelp} onChange={(v) => set({ intake: v })} />
              <div className="text-sm font-medium">
                <span>{pm.fields.target_countries}</span>
                <MultiSelect label={pm.fields.target_countries} placeholder={pm.anyCountry} value={draft.targetCountries} options={COUNTRIES} onChange={(v) => set({ targetCountries: v })} />
              </div>
            </div>
          </Section>

          <Section title={pm.groups.language} badge={<CompleteBadge {...stat.language} />} description={pm.languageHelp}>
            <div className="divide-y divide-line">
              {(["ielts", "toefl"] as const).map((t) => {
                const st = testState(t);
                return (
                  <div key={t} className="py-4 first:pt-0 last:pb-0">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <p className="font-medium">{t.toUpperCase()}</p>
                      <Select
                        variant="compact"
                        label={tr.f(pm.testStatus, { test: t.toUpperCase() })}
                        placeholder={null}
                        value={st}
                        options={[{ value: "none", label: pm.notTaken }, { value: "planned", label: pm.plannedOption }, { value: "taken", label: pm.taken }]}
                        onChange={(v) => setTest(t, (v ?? "none") as "none" | "planned" | "taken")}
                      />
                    </div>
                    {st === "taken" && t === "ielts" ? (
                      <div className="mt-3">
                        <p className="text-xs text-muted">{pm.sectionsHelp}</p>
                        <div className="mt-2 grid grid-cols-2 gap-3 sm:grid-cols-5">
                          {SECTION_NAMES.map((n) => (
                            <NumberField key={n} compact label={pm.sections[n]} value={lang.ielts.sections[n]} min={0} max={9} step={0.5} onCommit={(v) => setSection(n, v)} />
                          ))}
                          <NumberField compact label={pm.overall} value={lang.ielts.score} min={0} max={9} step={0.5} help={ieltsOverall(lang.ielts.sections) != null ? pm.calculated : undefined} onCommit={(v) => patchTest("ielts", { score: v })} />
                        </div>
                      </div>
                    ) : null}
                    {st === "taken" && t === "toefl" ? (
                      <div className="mt-3 max-w-40">
                        <NumberField compact label={pm.totalScore} value={lang.toefl.score} min={0} max={120} onCommit={(v) => patchTest("toefl", { score: v })} />
                      </div>
                    ) : null}
                  </div>
                );
              })}
            </div>
          </Section>

          <Section
            title={pm.groups.exams}
            badge={<CompleteBadge {...stat.exams} />}
            description={targetLabel ? tr.f(pm.examsFor, { level: targetLabel }) : pm.examsAll}
          >
            <div className="divide-y divide-line">
              {shownExams.map((meta) => {
                const entry = draft.exams.find((e) => e.name === meta.name);
                const st = entry?.state ?? "none";
                return (
                  <div key={meta.name} className="py-3 first:pt-0 last:pb-0">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <p className="font-medium">{meta.name}</p>
                      <Select
                        variant="compact"
                        label={tr.f(pm.testStatus, { test: meta.name })}
                        placeholder={null}
                        value={st}
                        options={[{ value: "none", label: pm.notTaken }, { value: "planned", label: pm.plannedOption }, { value: "passed", label: pm.taken }]}
                        onChange={(v) => setExam(meta.name, (v ?? "none") as ExamState | "none")}
                      />
                    </div>
                    {st === "passed" && meta.score ? (
                      <div className="mt-3 max-w-48">
                        <NumberField compact label={tr.locale === "en" ? meta.score.label : tr.f(pm.testScore, { test: meta.name })} value={entry?.score ?? null} min={meta.score.min} max={meta.score.max} onCommit={(v) => setExam(meta.name, "passed", v)} />
                      </div>
                    ) : null}
                  </div>
                );
              })}
            </div>
            {adding ? (
              <div className="slide-down mt-4 rounded-2xl bg-surface-2 p-4">
                <div className="flex flex-wrap items-end gap-3">
                  <div className="text-sm font-medium">
                    <span>{pm.exam}</span>
                    <Select
                      label={pm.examToAdd}
                      placeholder={pm.chooseExam}
                      value={pick}
                      options={[...addable.map((e) => ({ value: e.name, label: e.name })), { value: OTHER, label: pm.otherExam }]}
                      onChange={setPick}
                    />
                  </div>
                  {pick === OTHER ? (
                    <div className="min-w-48 flex-1">
                      <TextField label={pm.examName} value={custom || null} placeholder={pm.examHint} onChange={(v) => setCustom(v ?? "")} />
                    </div>
                  ) : null}
                  <Button onClick={addExam} disabled={!pick || (pick === OTHER && !custom.trim())}>{pm.add}</Button>
                  <Button variant="ghost" onClick={() => { setAdding(false); setPick(null); setCustom(""); }}>{m.common.cancel}</Button>
                </div>
              </div>
            ) : (
              <div className="mt-4"><Button variant="secondary" onClick={() => setAdding(true)}>{pm.addExam}</Button></div>
            )}
          </Section>

          <Section title={pm.groups.budget} badge={<CompleteBadge {...stat.budget} />}>
            <div className="grid gap-4 sm:grid-cols-2">
              <NumberField label={pm.budget} value={draft.budgetUsd} min={0} max={1000000} step={500} onCommit={(v) => set({ budgetUsd: v })} />
              <div>
                <p className="text-sm font-medium">{pm.fundingPreference}</p>
                <div className="mt-2.5">
                  <Pills
                    label={pm.fundingPreference}
                    value={draft.funding}
                    options={[{ value: "self", label: pm.funding.self }, { value: "scholarship", label: pm.funding.scholarship }, { value: "unsure", label: pm.funding.unsure }]}
                    onChange={(v) => set({ funding: v })}
                  />
                </div>
              </div>
            </div>
          </Section>

          {isSchool ? null : (
            <Section title={pm.groups.work} badge={<CompleteBadge {...stat.work} />} description={pm.workHelp}>
              <div className="grid gap-4 sm:grid-cols-2">
                <NumberField label={pm.fields.work_years} value={draft.workYears} min={0} max={60} step={0.5} onCommit={(v) => set({ workYears: v })} />
                <SelectField label={pm.workClose} value={draft.workField} placeholder={pm.notSet} options={WORK_FIELD.map((w) => ({ value: w, label: pm.workLong[w] }))} onChange={(v) => set({ workField: v as WorkField | null })} />
                <TextField label={pm.role} value={draft.workRole} placeholder={pm.roleHint} onChange={(v) => set({ workRole: v })} />
              </div>
            </Section>
          )}

          <Section title={pm.documentsTitle} badge={<CompleteBadge {...stat.docs} />}>
            <Field label={pm.documentsQuestion}>
              <div className="mt-2.5">
                <Pills label={pm.fields.documents_ready} value={draft.documentsReady} options={[{ value: true, label: pm.yes }, { value: false, label: pm.no }, { value: null, label: pm.notSure }]} onChange={(v) => set({ documentsReady: v })} />
              </div>
            </Field>
          </Section>

          <div className="flex flex-wrap items-center justify-between gap-3 pb-4">
            <Button variant="ghost" onClick={() => { setDraft(saved); setJustSaved(false); setError(null); }} disabled={!dirty || saving}>{pm.discard}</Button>
            <Button onClick={save} disabled={!dirty || saving}>{saving ? m.common.saving : pm.saveChanges}</Button>
          </div>
        </form>

        <aside className="space-y-5 lg:sticky lg:top-6">
          <Card>
            <div className="flex items-center gap-4">
              <ProgressRing percent={percent} size={64} />
              <div>
                <CardLabel>{pm.completeness}</CardLabel>
                <p className="mt-1 text-sm text-muted">{tr.f(pm.filled, { filled: fields.filter((f) => f.value != null).length, total: fields.length })}</p>
              </div>
            </div>
            <ul className="mt-4 divide-y divide-line text-sm">
              {checklist.map((c) => (
                <li key={c.label} className="flex items-center justify-between gap-3 py-2">
                  <span>{c.label}</span>
                  <span className={c.filled === c.total ? "font-medium text-success" : "text-muted"}>{c.filled === c.total ? pm.complete : tr.f(pm.ofTotal, { filled: c.filled, total: c.total })}</span>
                </li>
              ))}
            </ul>
          </Card>
          {percent < 100 ? (
            <Card>
              <h2 className="font-semibold">{pm.speedTitle}</h2>
              <p className="mt-1 text-sm text-muted">{pm.speedText}</p>
              <div className="mt-4 flex flex-wrap gap-2">
                <LinkButton href="/app/onboarding">{pm.editAi}</LinkButton>
                <LinkButton href="/programs" variant="secondary">{pm.findMatching}</LinkButton>
              </div>
            </Card>
          ) : (
            <Card>
              <h2 className="font-semibold">{pm.completeTitle}</h2>
              <p className="mt-1 text-sm text-muted">{pm.completeText} <Link href="/app/onboarding" className="underline">{pm.updateAi}</Link> {pm.completeTextEnd}</p>
              <div className="mt-4"><LinkButton href="/programs">{pm.findMatching}</LinkButton></div>
            </Card>
          )}
          <div className="flex flex-wrap gap-2">
            <Button variant="ghost" onClick={() => { setDraft(EMPTY_PROFILE); setJustSaved(false); }}>{pm.clear}</Button>
          </div>
          <p className="px-1 text-xs text-muted">
            {pm.keptNote} <Link href="/privacy" className="underline">{pm.whatWeKeep}</Link>
          </p>
        </aside>
      </div>
    </div>
  );
}
