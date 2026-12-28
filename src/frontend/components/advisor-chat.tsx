"use client";

import { useEffect, useState } from "react";
import { advisorFailureText, answerParts, isDataGap, loadProgrammeIds, MAX_QUESTION, REFUSAL_TITLE, verificationTargets, type AdvisorReply, type AdvisorSource } from "@/lib/advisor";
import { api } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { programs } from "@/lib/catalogue";
import { formatDate } from "@/lib/dates";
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
  const { shortlist, requirementsFor, ready } = useAppState();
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

  const applications = shortlist.map((s) => programs.find((p) => p.slug === s)).filter((p): p is (typeof programs)[number] => !!p);
  if (applications.length === 0) {
    return (
      <div>
        <PageHeader title="Advisor" subtitle="Answers use verified records only and always show their source." />
        <EmptyState title="Add a programme to your applications first" action={<LinkButton href="/programs">Browse programmes</LinkButton>}>
          The advisor answers questions about the programmes you applied to, so it needs at least one.
        </EmptyState>
      </div>
    );
  }
  const current = slug && shortlist.includes(slug) ? slug : applications[0].slug;
  const program = applications.find((p) => p.slug === current)!;
  const messages = threads[current] ?? [];
  const programmeId = ids.status === "ready" ? ids.ids.get(current) : undefined;
  const addMessage = (to: string, m: Omit<ChatMessage, "id">) => setThreads((t) => ({ ...t, [to]: [...(t[to] ?? []), { ...m, id: (t[to]?.length ?? 0) + 1 }] }));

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
      addMessage(to, toMessage(reply, to));
    } catch (error) {
      addMessage(to, { from: "assistant", text: advisorFailureText(error), time: nowTime() });
    } finally {
      setAsking(false);
    }
  }

  function toMessage(reply: AdvisorReply, to: string): Omit<ChatMessage, "id"> {
    const time = nowTime();
    if (reply.status === "answered") {
      return { from: "assistant", text: answerText(reply), time, extra: <Answer reply={reply} /> };
    }
    return { from: "assistant", text: reply.answer, time, extra: <Refusal reply={reply} targets={verificationTargets(reply, requirementsFor(to))} /> };
  }

  const unavailable =
    ids.status === "loading" ? (
      <p className="text-sm text-muted" aria-live="polite">Connecting to the advisor…</p>
    ) : ids.status === "error" ? (
      <p className="flex flex-wrap items-center gap-2 text-sm">
        Cannot reach Pathly, so the advisor cannot answer now.
        <Button variant="secondary" onClick={() => { setIds({ status: "loading" }); setAttempt((a) => a + 1); }}>Try again</Button>
      </p>
    ) : programmeId === undefined ? (
      <p className="text-sm">This programme is not in the advisor&apos;s catalogue yet. Read its requirements on the programme page or the official site.</p>
    ) : null;

  return (
    <div>
      <PageHeader title="Advisor" subtitle="Answers use verified records only and always show their source. If there is no verified source, the advisor says so." />
      <div className="grid gap-5 lg:grid-cols-[1fr_20rem] lg:items-start">
        <Card className={CHAT_FRAME}>
          <div className="mb-4 flex flex-wrap items-center gap-3 text-sm font-medium">
            <span>Context</span>
            <Select
              variant="pill"
              label="Context programme"
              placeholder={null}
              value={current}
              options={applications.map((p) => ({ value: p.slug, label: p.name }))}
              onChange={(v) => setSlug(v)}
            />
          </div>
          <MessageList
            messages={messages}
            typing={asking}
            label="Conversation"
            empty={<p className="rounded-2xl bg-surface-2 px-4 py-3 text-sm">Ask about a requirement of <strong>{program.name}</strong>. I answer from verified records and show where each answer comes from.</p>}
          />
          <div className="mt-4 space-y-3 border-t border-line pt-4">
            {unavailable ?? (
              <>
                <QuickReplies options={SUGGESTED} onPick={ask} disabled={asking} />
                <Composer label="Question" placeholder="Ask about a requirement" button="Ask" onSend={ask} disabled={asking} maxLength={MAX_QUESTION} />
              </>
            )}
            <p className="text-xs text-muted">Questions go to an AI language model after e-mails, phone and identity numbers are removed; they are kept as your chat history. Answers use verified records only. Check the official page before you apply.</p>
          </div>
        </Card>
        <Card className="text-sm">
          <h2 className="font-semibold">How answers work</h2>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-muted">
            <li>Only Verified records are used as facts.</li>
            <li>Every answer cites its source and date.</li>
            <li>Outdated, missing or conflicting data is named as such.</li>
            <li>No guesses about deadlines or rules, and no chance-of-admission numbers.</li>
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
  return (
    <div className="space-y-2">
      <ol className="space-y-2" aria-label="Sources">
        {reply.sources.map((s, i) => (
          <li key={s.chunk_id} className="rounded-xl border border-line bg-surface p-3 text-sm" data-source={s.chunk_id}>
            <p className="flex items-center gap-1.5 font-medium">
              <IconShieldCheck size={14} /> [{i + 1}] {s.source_title}
              <StatusBadge status="verified" />
            </p>
            <p className="mt-1 text-muted">&quot;{s.text}&quot;</p>
            <p className="mt-1 flex flex-wrap items-center gap-2">
              <SourceChip source={chipSource(s)} date={s.verified_at} />
              {s.valid_until ? <span className="text-xs text-muted">valid until {formatDate(s.valid_until)}</span> : null}
            </p>
          </li>
        ))}
      </ol>
      <Notices reply={reply} />
    </div>
  );
}

function Notices({ reply }: { reply: AdvisorReply }) {
  if (reply.notices.length === 0) return null;
  return (
    <ul className="space-y-1 text-sm" aria-label="Records not used">
      {reply.notices.map((n) => (
        <li key={`${n.kind}-${n.record_kind}-${n.label}`} className="flex flex-wrap items-center gap-2">
          <StatusBadge status={n.status} />
          <span>{n.label}</span>
          <a href={n.source_url} target="_blank" rel="noreferrer noopener" className="text-xs text-primary underline-offset-2 hover:underline">
            {n.source_title}
          </a>
          <span className="text-xs text-muted">{n.verified_at ? `Last verified ${formatDate(n.verified_at)}` : "not verified"}</span>
          {n.conflict_note ? <span className="text-muted">{n.conflict_note}</span> : null}
        </li>
      ))}
    </ul>
  );
}

function Refusal({ reply, targets }: { reply: AdvisorReply; targets: string[] }) {
  const { requests, requestVerification } = useAppState();
  const title = reply.status === "answered" ? null : REFUSAL_TITLE[reply.status];
  const sent = targets.length > 0 && targets.every((id) => requests.includes(id));
  return (
    <div className="space-y-2 rounded-xl border border-line bg-surface p-3 text-sm" data-refusal={reply.status}>
      <p className="flex items-center gap-1.5 font-medium">
        <IconInfo size={14} /> {title}
      </p>
      <Notices reply={reply} />
      <div className="flex flex-wrap items-center gap-2">
        {reply.official_url ? (
          <a href={reply.official_url} target="_blank" rel="noreferrer noopener" className="text-primary underline-offset-2 hover:underline">
            Open the official page
          </a>
        ) : null}
        {isDataGap(reply.status) && targets.length > 0 ? (
          <Button variant="secondary" disabled={sent} onClick={() => targets.forEach(requestVerification)}>
            {sent ? "Verification requested" : "Request verification"}
          </Button>
        ) : null}
      </div>
    </div>
  );
}
