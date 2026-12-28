/**
 * Advisor chat on the API (S3, DIP-63): the parts without React.
 *
 * `POST /advisor/ask` either answers from Verified records, marking each statement with
 * `[C<chunk_id>]` and listing the cited passages in `sources`, or refuses with one reason and a
 * fixed text. These helpers turn a reply into what the chat shows.
 */
import { ApiError, NETWORK_ERROR, type Client } from "./api/client";
import type { components } from "./api/schema";
import type { Requirement } from "./types";

export type AdvisorReply = components["schemas"]["AdvisorReply"];
export type AdvisorSource = components["schemas"]["Source"];
export type AdvisorStatus = AdvisorReply["status"];

/** Longest question the API reads (MAX_QUESTION of the backend). */
export const MAX_QUESTION = 500;

/** A piece of the answer: plain text, or a citation numbered by the order of `sources`. */
export type AnswerPart = { text: string } | { cite: number; source: AdvisorSource };

const CITATION = /\[C(\d+)\]/g;

/** Splits the answer at its `[C<id>]` marks; a mark of a passage not in `sources` is dropped. */
export function answerParts(reply: Pick<AdvisorReply, "answer" | "sources">): AnswerPart[] {
  const parts: AnswerPart[] = [];
  let last = 0;
  for (const match of reply.answer.matchAll(CITATION)) {
    const before = reply.answer.slice(last, match.index);
    if (before) parts.push({ text: before });
    const index = reply.sources.findIndex((s) => s.chunk_id === Number(match[1]));
    if (index >= 0) parts.push({ cite: index + 1, source: reply.sources[index] });
    last = match.index + match[0].length;
  }
  const rest = reply.answer.slice(last);
  if (rest) parts.push({ text: rest });
  return parts;
}

/** A short title for each refusal reason, shown above the advisor's fixed text. */
export const REFUSAL_TITLE: Record<Exclude<AdvisorStatus, "answered">, string> = {
  off_topic: "Not an admission question",
  programme_not_in_catalogue: "Programme not in the catalogue",
  no_verified_sources: "No verified source",
  record_stale: "The record is out of date",
  record_conflict: "Sources disagree",
  not_answerable: "Not in the verified records",
  invalid_citation: "Answer could not be checked",
  unsupported_figure: "Answer could not be checked",
  incomplete_answer: "Answer could not be checked",
};

/** Refusals caused by missing, outdated or conflicting data: an administrator can fix those. */
const DATA_GAPS: ReadonlySet<AdvisorStatus> = new Set(["no_verified_sources", "record_stale", "record_conflict", "not_answerable"]);

export function isDataGap(status: AdvisorStatus): boolean {
  return DATA_GAPS.has(status);
}

/**
 * The programme's requirements a refusal is about, for "Request verification": the kinds named by
 * the Stale or Conflict notices, else the kinds the question was mapped to. Records that are not
 * Verified come first; deadlines have no requirement to request.
 */
export function verificationTargets(reply: Pick<AdvisorReply, "status" | "notices" | "scope">, requirements: Requirement[]): string[] {
  if (!isDataGap(reply.status)) return [];
  const fromNotices = reply.notices.filter((n) => n.kind === "requirement").map((n) => n.record_kind);
  const kinds = new Set<string>(fromNotices.length ? fromNotices : reply.scope.requirement_types);
  const matching = requirements.filter((r) => kinds.has(r.kind));
  const open = matching.filter((r) => r.status !== "verified");
  return (open.length ? open : matching).map((r) => r.id);
}

/** What the chat says when a question got no reply at all (nothing was stored). */
export function advisorFailureText(error: unknown): string {
  if (!(error instanceof ApiError)) return "Something went wrong on this page. Reload it and ask again.";
  if (error.code === NETWORK_ERROR) return "Cannot reach Pathly. Check your connection and ask again.";
  switch (error.status) {
    case 401:
      return "Your session has ended. Log in again to ask the advisor.";
    case 403:
      return "Only applicant accounts can ask the advisor.";
    case 404:
      return "This programme is not in the Pathly catalogue yet, so the advisor cannot answer about it. Check its official page.";
    case 429:
      return error.retryAfter
        ? `You have asked many questions in a short time. Try again in ${error.retryAfter} seconds.`
        : "You have asked many questions in a short time. Try again in a minute.";
    case 502:
    case 503:
      return "The advisor is not available right now. Try again in a few minutes, or read the requirements on the programme page.";
    default:
      return error.status >= 500 ? "The advisor could not answer right now. Try again in a few minutes." : error.message;
  }
}

/** Catalogue slug to the API's programme id; the advisor takes the id. */
export async function loadProgrammeIds(client: Client): Promise<Map<string, number>> {
  const ids = new Map<string, number>();
  const limit = 200;
  for (let offset = 0; ; offset += limit) {
    const page = await client.request("get", "/programs", { query: { limit, offset } });
    for (const p of page.items) ids.set(p.slug, p.id);
    if (offset + limit >= page.total) return ids;
  }
}
