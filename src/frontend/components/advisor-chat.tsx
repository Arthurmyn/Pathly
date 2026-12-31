"use client";

import { useEffect, useState } from "react";
import { advisorFailureText, answerParts, loadProgrammeIds, MAX_QUESTION, type AdvisorReply, type AdvisorSource } from "@/lib/advisor";
import { api } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { useApplications } from "@/lib/use-applications";
import { useI18n } from "@/lib/i18n/store";
import type { Source, SourceTier } from "@/lib/types";
import { useAppState } from "./app-state";
import { StatusBadge } from "./badges";
import { Select } from "./form-controls";
import { CHAT_FRAME, Composer, MessageList, QuickReplies, nowTime, type ChatMessage } from "./chat";
import { IconInfo, IconShieldCheck } from "./icons";
import { SourceChip } from "./source-chip";
import { Button, Card, EmptyState, LinkButton, PageHeader } from "./ui";

const SUGGESTED = ["What TOEFL score do I need?", "What GPA is required?", "Which exams do I need?", "When is the application deadline?"];

type Ids = { status: "loading" } | { status: "error" } | { status: "ready"; ids: Map<string, number> };

const chipSource = (s: Pick<AdvisorSource, "source_url" | "source_title" | "source_tier">): Source => ({
  url: s.source_url,
  title: s.source_title,
  tier: s.source_tier as SourceTier,
});

/**
 * The advisor on the API (S3, DIP-63): answers come only from Verified records and cite each
 * source with its verification date; without a verified source the advisor refuses, says why and
 * offers to request verification of the record.
 */
export function AdvisorChat() {
  const { ready } = useAppState();
  const { state: apps, reload } = useApplications();
  const t = useI18n();
  const a = t.m.advisor;
  const token = useAuth().session?.token ?? null;
  const [slug, setSlug] = useState<string | null>(null);
  const [asking, setAsking] = useState(false);
  // One conversation per programme, so switching the context shows that programme's own thread.
  const [threads, setThreads] = useState<{ [slug: string]: ChatMessage[] }>({});
  const [conversations, setConversations] = useState<{ [slug: string]: number }>({});
  const [ids, setIds] = useState<Ids>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    loadProgrammeIds(api).then(
      (map) => !cancelled && setIds({ status: "ready", ids: map }),
      () => !cancelled && setIds({ status: "error" }),
    );
    return () => {
      cancelled = true;
    };
  }, [attempt]);

  if (!ready) return <div className="min-h-[60vh]" aria-busy="true" />;

  if (apps.status === "loading" || apps.status === "signed-out") {
    return <div><PageHeader title={a.title} subtitle={a.subtitle} /><p className="text-sm text-muted" role="status" aria-busy="true">{a.connecting}</p></div>;
  }
  if (apps.status === "error") {
    return (
      <div>
        <PageHeader title={a.title} subtitle={a.subtitle} />
        <EmptyState title={t.m.applications.loadError} action={<Button variant="secondary" onClick={reload}>{t.m.common.tryAgain}</Button>}>{apps.message}</EmptyState>
      </div>
    );
  }
  const applications = apps.items.filter((x) => ["shortlisted", "preparing", "submitted"].includes(x.status)).map((x) => x.programme);
  if (applications.length === 0) {
    return (
      <div>
        <PageHeader title={a.title} subtitle={a.subtitle} />
        <EmptyState title={a.noApplications} action={<LinkButton href="/programs">{a.browse}</LinkButton>}>
          {a.noApplicationsText}
        </EmptyState>
      </div>
    );
  }
  const current = slug && applications.some((p) => p.slug === slug) ? slug : applications[0].slug;
  const program = applications.find((p) => p.slug === current)!;
  const messages = threads[current] ?? [];
  const programmeId = ids.status === "ready" ? ids.ids.get(current) : undefined;
  const addMessage = (to: string, m: Omit<ChatMessage, "id">) => setThreads((all) => ({ ...all, [to]: [...(all[to] ?? []), { ...m, id: (all[to]?.length ?? 0) + 1 }] }));

  async function ask(text: string) {
    const to = current;
    if (programmeId === undefined) return;
    addMessage(to, { from: "user", text, time: nowTime() });
    setAsking(true);
    try {
      const reply = await api.request("post", "/advisor/ask", {
        token,
        body: { question: text, programme_id: programmeId, conversation_id: conversations[to] ?? null },
      });
      setConversations((c) => ({ ...c, [to]: reply.conversation_id }));
      addMessage(to, toMessage(reply));
    } catch (error) {
      addMessage(to, { from: "assistant", text: advisorFailureText(error, t), time: nowTime() });
    } finally {
      setAsking(false);
    }
  }

  function toMessage(reply: AdvisorReply): Omit<ChatMessage, "id"> {
    const time = nowTime();
    if (reply.status === "answered") {
      return { from: "assistant", text: answerText(reply), time, extra: <Answer reply={reply} /> };
    }
    return { from: "assistant", text: reply.answer, time, extra: <Refusal reply={reply} /> };
  }

  const unavailable =
    ids.status === "loading" ? (
      <p className="text-sm text-muted" aria-live="polite">{a.connecting}</p>
    ) : ids.status === "error" ? (
      <p className="flex flex-wrap items-center gap-2 text-sm">
        {a.offline}
        <Button variant="secondary" onClick={() => { setIds({ status: "loading" }); setAttempt((n) => n + 1); }}>{t.m.common.tryAgain}</Button>
      </p>
    ) : programmeId === undefined ? (
      <p className="text-sm">{a.notInCatalogue}</p>
    ) : null;

  return (
    <div>
      <PageHeader title={a.title} subtitle={a.subtitleLong} />
      <div className="grid grid-cols-[minmax(0,1fr)] gap-5 lg:grid-cols-[minmax(0,1fr)_20rem] lg:items-start">
        <Card className={CHAT_FRAME}>
          <div className="mb-4 flex flex-wrap items-center gap-3 text-sm font-medium">
            <span>{a.context}</span>
            <Select
              variant="pill"
              label={a.contextProgramme}
              placeholder={null}
              value={current}
              options={applications.map((p) => ({ value: p.slug, label: p.name }))}
              onChange={(v) => setSlug(v)}
            />
          </div>
          <MessageList
            messages={messages}
            typing={asking}
            label={a.conversation}
            empty={<p className="rounded-2xl bg-surface-2 px-4 py-3 text-sm">{t.f(a.empty, { programme: program.name })}</p>}
          />
          <div className="mt-4 space-y-3 border-t border-line pt-4">
            {unavailable ?? (
              <>
                <QuickReplies options={SUGGESTED} onPick={ask} disabled={asking} />
                <Composer label={a.question} placeholder={a.questionHint} button={a.ask} onSend={ask} disabled={asking} maxLength={MAX_QUESTION} />
              </>
            )}
            {t.locale !== "en" ? <p className="text-xs" role="note">{a.englishOnly}</p> : null}
            <p className="text-xs text-muted">{a.privacy}</p>
          </div>
        </Card>
        <Card className="text-sm">
          <h2 className="font-semibold">{a.howTitle}</h2>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-muted">
            <li>{a.how.verified}</li>
            <li>{a.how.cites}</li>
            <li>{a.how.gaps}</li>
            <li>{a.how.guesses}</li>
          </ul>
        </Card>
      </div>
    </div>
  );
}

/** The answer with its `[C<id>]` marks as numbers [1], [2] that match the source list. */
function answerText(reply: AdvisorReply): string {
  return answerParts(reply)
    .map((p) => ("cite" in p ? `[${p.cite}]` : p.text))
    .join("");
}

function Answer({ reply }: { reply: AdvisorReply }) {
  const { m, f, date } = useI18n();
  return (
    <div className="space-y-2">
      <ol className="space-y-2" aria-label={m.advisor.sources}>
        {reply.sources.map((s, i) => (
          <li key={s.chunk_id} className="rounded-xl border border-line bg-surface p-3 text-sm" data-source={s.chunk_id}>
            <p className="flex items-center gap-1.5 font-medium">
              <IconShieldCheck size={14} /> [{i + 1}] {s.source_title}
              <StatusBadge status="verified" />
            </p>
            <p className="mt-1 text-muted">&quot;{s.text}&quot;</p>
            <p className="mt-1 flex flex-wrap items-center gap-2">
              <SourceChip source={chipSource(s)} date={s.verified_at} />
              {s.valid_until ? <span className="text-xs text-muted">{f(m.advisor.validUntil, { date: date(s.valid_until) })}</span> : null}
            </p>
          </li>
        ))}
      </ol>
      <Notices reply={reply} />
    </div>
  );
}

function Notices({ reply }: { reply: AdvisorReply }) {
  const { m, f, date } = useI18n();
  if (reply.notices.length === 0) return null;
  return (
    <ul className="space-y-1 text-sm" aria-label={m.advisor.notUsed}>
      {reply.notices.map((n) => (
        <li key={`${n.kind}-${n.record_kind}-${n.label}`} className="flex flex-wrap items-center gap-2">
          <StatusBadge status={n.status} />
          <span>{n.label}</span>
          <a href={n.source_url} target="_blank" rel="noreferrer noopener" className="text-xs text-primary underline-offset-2 hover:underline">
            {n.source_title}
          </a>
          <span className="text-xs text-muted">{n.verified_at ? f(m.advisor.lastVerified, { date: date(n.verified_at) }) : m.source.notVerified}</span>
          {n.conflict_note ? <span className="text-muted">{n.conflict_note}</span> : null}
        </li>
      ))}
    </ul>
  );
}

function Refusal({ reply }: { reply: AdvisorReply }) {
  const { m } = useI18n();
  const title = reply.status === "answered" ? null : m.advisor.refusal[reply.status];
  return (
    <div className="space-y-2 rounded-xl border border-line bg-surface p-3 text-sm" data-refusal={reply.status}>
      <p className="flex items-center gap-1.5 font-medium">
        <IconInfo size={14} /> {title}
      </p>
      <Notices reply={reply} />
      <div className="flex flex-wrap items-center gap-2">
        {reply.official_url ? (
          <a href={reply.official_url} target="_blank" rel="noreferrer noopener" className="text-primary underline-offset-2 hover:underline">
            {m.advisor.official}
          </a>
        ) : null}
      </div>
    </div>
  );
}
