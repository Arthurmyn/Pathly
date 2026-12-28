/**
 * Administrator panel on the API (DIP-64): the parts without React.
 *
 * The queue is `GET /admin/queue`; a record is `GET /admin/requirements/{id}` with its log
 * `GET /admin/requirements/{id}/log`; a status change is `PATCH /admin/requirements/{id}/status`
 * and is written to the verification log by the backend. Programmes, requirements and sources are
 * edited through the `/admin` catalogue endpoints.
 */
import { ApiError, NETWORK_ERROR, type Client } from "./api/client";
import type { components } from "./api/schema";
import { formatDate } from "./dates";

export type QueueItem = components["schemas"]["QueueItem"];
export type Queue = components["schemas"]["Queue"];
export type LogEntry = components["schemas"]["LogEntry"];
export type AdminRequirement = components["schemas"]["RequirementOut"];
export type AdminSource = components["schemas"]["SourceOut"];
export type AdminProgramme = components["schemas"]["ProgrammeOut"];
export type AdminProgrammeDetail = components["schemas"]["ProgrammeDetail"];
export type AdminUniversity = components["schemas"]["UniversityOut"];
export type RequirementFields = components["schemas"]["RequirementFields"];
export type ProgrammeIn = components["schemas"]["ProgrammeIn"];
export type RecordStatus = components["schemas"]["DataStatus"];
export type QueueStatus = Exclude<RecordStatus, "verified">;

export const QUEUE_ORDER: QueueStatus[] = ["conflict", "stale", "missing", "unverified"];

/** The status changes an administrator may make: the same table as the backend's (FR-07). */
const ALLOWED: Record<RecordStatus, RecordStatus[]> = {
  missing: ["unverified"],
  unverified: ["verified", "conflict", "missing"],
  verified: ["verified", "stale", "conflict", "unverified"],
  stale: ["verified", "unverified", "conflict", "missing"],
  conflict: ["verified", "unverified", "missing"],
};

export function nextStatuses(current: RecordStatus): RecordStatus[] {
  return ALLOWED[current];
}

/** What a target status still needs before the backend accepts it; null when nothing. */
export function statusChangeProblem(
  target: RecordStatus,
  record: { value: unknown; tier: number | null },
  form: { note: string; value: string },
): string | null {
  if (target === "verified" && record.tier !== 1) return "Only a Tier 1 source can make a record Verified. Choose an official source first.";
  if (target === "verified" && record.value == null) return "Enter a value from the source (as Unverified) before verifying.";
  if (target === "conflict" && !form.note.trim()) return "Say in the note which sources disagree.";
  if (target === "unverified" && record.value == null && !form.value.trim()) return "Enter the value you read on the source.";
  return null;
}

/** Why a record is in its queue, for the table. */
export function queueReason(item: Pick<QueueItem, "status" | "stored_status" | "conflict_note" | "valid_until" | "source" | "source_changed">): string {
  const changed = item.source_changed ? " The source page changed since it was checked." : "";
  switch (item.status) {
    case "conflict":
      return (item.conflict_note ?? "Two sources disagree.") + changed;
    case "stale":
      return (item.valid_until ? `Validity ended on ${formatDate(item.valid_until)}; check the source again.` : "Check the source again.") + changed;
    case "missing":
      return "No value is stored yet." + changed;
    case "unverified":
      if (item.source.tier !== 1) return `Only a Tier ${item.source.tier} source; needs an official source.` + changed;
      return (item.stored_status === "verified" ? "Verified, but no longer counts as verified today." : "Entered but not reviewed yet.") + changed;
    default:
      return changed.trim();
  }
}

/**
 * The value typed in a form, in the shape the API checks: a number for `gte` and `lte`, a list for
 * `in` (comma-separated), and for `eq` true/false, a number or the text. Empty is null (no value).
 */
export function parseValue(operator: string, text: string): unknown {
  const t = text.trim();
  if (t === "") return null;
  const number = Number(t);
  switch (operator) {
    case "gte":
    case "lte":
      return Number.isFinite(number) ? number : t;
    case "in":
      return t
        .split(",")
        .map((x) => x.trim())
        .filter(Boolean)
        .map((x) => (x !== "" && Number.isFinite(Number(x)) ? Number(x) : x));
    default:
      if (t === "true" || t === "false") return t === "true";
      return Number.isFinite(number) ? number : t;
  }
}

/** A stored value as text for a form or a table; "" when there is none. */
export function valueText(value: unknown): string {
  if (value == null) return "";
  return Array.isArray(value) ? value.join(", ") : String(value);
}

function validationText(detail: unknown): string | null {
  if (!Array.isArray(detail) || detail.length === 0) return null;
  return detail
    .map((d) => {
      const item = d as { loc?: unknown; msg?: unknown };
      const loc = Array.isArray(item.loc) ? item.loc.filter((x) => x !== "body") : [];
      const msg = typeof item.msg === "string" ? item.msg.replace(/^Value error, /, "") : "is not valid";
      return loc.length ? `${loc.join(".")}: ${msg}` : msg;
    })
    .join("; ");
}

/** A sentence for the administrator; `doing` is what failed, for example "change the status". */
export function adminErrorText(error: unknown, doing: string): string {
  if (!(error instanceof ApiError)) return `Something went wrong on this page and we could not ${doing}. Reload the page and try again.`;
  if (error.code === NETWORK_ERROR) return `Cannot reach Pathly, so we could not ${doing}. Check your connection and try again.`;
  switch (error.status) {
    case 401:
      return "Your session has ended. Log in again to continue.";
    case 403:
      return "Only administrators can do this.";
    case 404:
      return "This record no longer exists. Go back to the queue.";
    case 409:
      return `Not changed: ${error.message}`;
    case 422:
      return `Please correct: ${validationText(error.detail) ?? error.message}`;
    default:
      return error.status >= 500 ? `Pathly could not ${doing} right now. Try again in a few minutes.` : error.message;
  }
}

/** Every record in the queues today, read page by page; `counts` is per queue. */
export async function fetchQueue(client: Client, token: string | null, signal?: AbortSignal): Promise<Queue> {
  const limit = 500;
  const items: QueueItem[] = [];
  for (let offset = 0; ; offset += limit) {
    const page = await client.request("get", "/admin/queue", { token, query: { limit, offset }, signal });
    items.push(...page.items);
    if (offset + limit >= page.total) return { counts: page.counts, total: page.total, items };
  }
}

/** Every item of a list endpoint that pages with limit and offset but gives no total. */
export async function allPages<T>(read: (limit: number, offset: number) => Promise<T[]>, limit = 500): Promise<T[]> {
  const all: T[] = [];
  for (let offset = 0; ; offset += limit) {
    const page = await read(limit, offset);
    all.push(...page);
    if (page.length < limit) return all;
  }
}

/** A slug the API accepts: lower-case words joined by single hyphens. */
export function slugOf(text: string): string {
  return text
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 120)
    .replace(/-+$/g, "");
}
