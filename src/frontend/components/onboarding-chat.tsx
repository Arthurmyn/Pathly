"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { extractionFailure, extractionReply, keepEdits, MAX_MESSAGE, missingRequired, openingMessage, REQUIRED_FIELDS, type Draft } from "@/lib/onboarding";
import type { ApiProfile } from "@/lib/profile-api";
import { useI18n } from "@/lib/i18n/store";
import { profileErrorText, stillNeededText } from "@/lib/profile-messages";
import { useAppState } from "./app-state";
import { CHAT_FRAME, Composer, MessageList, nowTime, type ChatMessage } from "./chat";
import { ProposalEditor } from "./proposal-editor";
import { Button, Card, LinkButton, PageHeader } from "./ui";

type Load = { status: "loading" } | { status: "error"; error: unknown } | { status: "ready"; draft: Draft };

/**
 * AI onboarding on the API (S1, DIP-59): the applicant writes in their own words, the API proposes
 * profile values and asks for what is missing, and the applicant checks, edits and confirms the
 * proposal. When the language model fails, the same panel (or the profile form) takes the profile
 * by hand.
 */
export function OnboardingChat() {
  const { ready } = useAppState();
  const token = useAuth().session?.token ?? null;
  const t = useI18n();
  const o = t.m.onboarding;
  const [load, setLoad] = useState<Load>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!ready || !token) return;
    let cancelled = false;
    api.request("get", "/onboarding/draft", { token }).then(
      (draft) => {
        if (!cancelled) setLoad({ status: "ready", draft });
      },
      (error: unknown) => {
        if (!cancelled) setLoad({ status: "error", error });
      },
    );
    return () => {
      cancelled = true;
    };
  }, [ready, token, attempt]);

  function restart() {
    setLoad({ status: "loading" });
    setAttempt((a) => a + 1);
  }

  if (load.status === "error") {
    return (
      <Card className="mx-auto max-w-lg">
        <h1 className="text-lg font-semibold">{o.openError}</h1>
        <p className="mt-2 text-sm text-muted" role="alert">{profileErrorText(load.error, "open", t)}</p>
        <div className="mt-4 flex flex-wrap gap-2">
          <Button onClick={restart}>{t.m.common.tryAgain}</Button>
          <LinkButton href="/app/profile" variant="secondary">{o.fillForm}</LinkButton>
        </div>
      </Card>
    );
  }
  if (load.status === "loading" || !token) {
    return <div className="min-h-[60vh] text-sm text-muted" role="status" aria-busy="true"><h1 className="sr-only">{t.m.nav.onboarding}</h1>{o.loading}</div>;
  }
  return <Conversation key={attempt} initial={load.draft} token={token} onRestart={restart} />;
}

function AiNotice() {
  const { m } = useI18n();
  return (
    <div role="note" className="mb-5 rounded-[20px] border border-line bg-surface p-4 text-sm shadow-[var(--shadow)]">
      <p className="font-medium">{m.onboarding.noticeTitle}</p>
      <p className="mt-1 text-muted">
        {m.onboarding.notice}{" "}
        <Link href="/app/profile" className="underline">{m.onboarding.fillForm}</Link>.
      </p>
    </div>
  );
}

/**
 * Saves what the panel shows. The draft is confirmed (and closed) whenever one is open, also one the
 * page does not know of: a failed model call opens a draft too, and a draft left open would bring
 * back its old values later. Without a draft (404) the profile is saved directly.
 */
async function confirmOrSave(token: string, profile: ApiProfile) {
  try {
    return await api.request("post", "/onboarding/draft/confirm", { token, body: { confirmed: true, profile } });
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return api.request("put", "/profile", { token, body: profile });
    throw error;
  }
}

function Conversation({ initial, token, onRestart }: { initial: Draft; token: string; onRestart: () => void }) {
  const { today, setServerProfile } = useAppState();
  const t = useI18n();
  const o = t.m.onboarding;
  const [draft, setDraft] = useState<Draft>(initial);
  const [edits, setEdits] = useState<Partial<ApiProfile>>({});
  const [messages, setMessages] = useState<ChatMessage[]>(() => [{ id: 1, from: "assistant", text: openingMessage(initial, t) }]);
  const [sending, setSending] = useState(false);
  const [manual, setManual] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  const shown: ApiProfile = { ...draft.proposal, ...edits };
  const missing = missingRequired(shown);
  const given = REQUIRED_FIELDS.length - missing.length;
  const percent = Math.round((given / REQUIRED_FIELDS.length) * 100);
  const hasDraft = draft.status === "open";

  const say = (from: ChatMessage["from"], text: string) => setMessages((m) => [...m, { id: m.length + 1, from, text, time: nowTime() }]);

  async function send(text: string) {
    say("user", text);
    setSending(true);
    setSaved(false);
    try {
      const next = await api.request("post", "/onboarding/extract", { token, body: { text } });
      setEdits((e) => keepEdits(draft.proposal, next.proposal, e));
      setDraft(next);
      setManual(false); // the assistant answers again
      say("assistant", extractionReply(draft.proposal, next, t));
    } catch (error) {
      const failure = extractionFailure(error, t);
      say("assistant", failure.text);
      if (failure.manual) setManual(true);
    } finally {
      setSending(false);
    }
  }

  function edit(patch: Partial<ApiProfile>) {
    setEdits((e) => ({ ...e, ...patch }));
    setSaved(false);
    setSaveError(null);
  }

  async function save() {
    if (missing.length) {
      setSaveError(stillNeededText(missing, t));
      return;
    }
    setSaving(true);
    setSaveError(null);
    try {
      const stored = await confirmOrSave(token, shown);
      setServerProfile(stored);
      const { updated_at: _updated, ...proposal } = stored;
      void _updated;
      setDraft({ ...draft, id: null, status: "not_started", proposal, missing: [], questions: [], rejected: [], ready_to_confirm: true });
      setEdits({});
      setSaved(true);
      say("assistant", o.savedReply);
    } catch (error) {
      setSaveError(profileErrorText(error, "save", t));
    } finally {
      setSaving(false);
    }
  }

  async function startOver() {
    try {
      await api.request("delete", "/onboarding/draft", { token });
    } catch (error) {
      // No open draft any more is what starting over wants anyway.
      if (!(error instanceof ApiError && error.status === 404)) {
        setSaveError(profileErrorText(error, "discard", t));
        return;
      }
    }
    onRestart();
  }

  return (
    <div>
      <PageHeader title={o.title} subtitle={o.subtitle} />
      <AiNotice />

      <div className="mb-5 rounded-[20px] border border-line bg-surface p-4 shadow-[var(--shadow)]">
        <div className="flex items-center justify-between gap-3 text-sm">
          <p className="font-medium">{t.f(o.given, { given, total: REQUIRED_FIELDS.length })}</p>
          <p className="font-semibold tabular-nums">{percent}%</p>
        </div>
        <div className="mt-2 h-2 overflow-hidden rounded-full bg-surface-2" role="progressbar" aria-label={o.needed} aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100}>
          <div className="bar-reveal h-full rounded-full bg-primary transition-[width] duration-500" style={{ width: `${percent}%` }} />
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-[1fr_24rem] lg:items-start">
        <Card className={CHAT_FRAME}>
          <MessageList messages={messages} typing={sending} label={o.conversation} />
          <div className="mt-4 space-y-3 border-t border-line pt-4">
            {manual ? (
              <div className="rounded-2xl bg-surface-2 p-3 text-sm" role="status">
                <p className="font-medium">{o.manualTitle}</p>
                <p className="mt-1 text-muted">{o.manualText}</p>
                <div className="mt-2"><LinkButton href="/app/profile" variant="secondary">{o.openForm}</LinkButton></div>
              </div>
            ) : null}
            <Composer label={o.message} placeholder={o.messageHint} onSend={send} disabled={sending} maxLength={MAX_MESSAGE} />
          </div>
        </Card>

        <aside aria-label={o.proposedAria}>
          <Card>
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="font-semibold">{hasDraft ? o.proposed : o.yours}</h2>
              <p className="text-xs text-muted">{hasDraft ? o.proposedNote : o.savedNote}</p>
            </div>
            <div className="mt-4">
              <ProposalEditor value={shown} missing={missing} today={today} onChange={edit} />
            </div>
            <p className="mt-4 min-h-5 text-sm" role="status" aria-live="polite">
              {saved ? <span className="text-success">{o.savedOk}</span> : null}
            </p>
            {saveError ? <p className="text-sm text-danger" role="alert">{saveError}</p> : null}
            <div className="mt-3 flex flex-wrap gap-2">
              <Button onClick={() => void save()} disabled={saving || sending}>{saving ? t.m.common.saving : hasDraft ? o.confirm : o.saveProfile}</Button>
              {hasDraft ? <Button variant="ghost" onClick={() => void startOver()} disabled={saving || sending}>{o.startOver}</Button> : null}
            </div>
            <p className="mt-3 text-xs text-muted">
              {hasDraft ? o.nothingSaved : o.tellOrEdit} {o.onlyConfirmed}
            </p>
          </Card>
        </aside>
      </div>
    </div>
  );
}
