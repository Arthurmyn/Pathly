/**
 * Application tracker, checklist and reminder settings from the API (DIP-65): the shortlist with
 * statuses, status changes, ticks on the checklist and the e-mail reminder settings.
 */
import { api, type Client } from "./api/client";
import type { components } from "./api/schema";

export type Application = components["schemas"]["ApplicationOut"];
export type ApplicationStatus = Application["status"];
export type Checklist = components["schemas"]["ChecklistOut"];
export type ChecklistItem = components["schemas"]["ChecklistItemOut"];
export type ReminderSettings = components["schemas"]["ReminderSettingsOut"];

export const STATUS_LABEL: Record<ApplicationStatus, string> = {
  shortlisted: "Shortlisted",
  preparing: "Preparing",
  submitted: "Submitted",
  accepted: "Accepted",
  rejected: "Rejected",
  withdrawn: "Withdrawn",
  enrolled: "Enrolled",
};

/** What the applicant does to reach a status, for the button. */
export const STATUS_ACTION: Record<ApplicationStatus, string> = {
  shortlisted: "Back to shortlist",
  preparing: "I am preparing it",
  submitted: "I submitted it",
  accepted: "I was accepted",
  rejected: "I was rejected",
  withdrawn: "Withdraw",
  enrolled: "I am enrolled",
};

export const listApplications = (token: string, client: Client = api, signal?: AbortSignal) =>
  client.request("get", "/applications", { token, query: {}, signal });

export const changeStatus = (id: number, status: ApplicationStatus, token: string, client: Client = api) =>
  client.request("patch", "/applications/{application_id}", { token, path: { application_id: id }, body: { status } });

export const addToShortlist = (programmeId: number, token: string, client: Client = api) =>
  client.request("post", "/applications", { token, body: { programme_id: programmeId } });

export const removeApplication = (id: number, token: string, client: Client = api) =>
  client.request("delete", "/applications/{application_id}", { token, path: { application_id: id } });

export const getChecklist = (id: number, token: string, client: Client = api, signal?: AbortSignal) =>
  client.request("get", "/applications/{application_id}/checklist", { token, path: { application_id: id }, query: {}, signal });

export const tickItem = (id: number, key: string, done: boolean, token: string, client: Client = api) =>
  client.request("put", "/applications/{application_id}/checklist/{item_key}", { token, path: { application_id: id, item_key: key }, body: { done } });

export const getReminderSettings = (token: string, client: Client = api, signal?: AbortSignal) =>
  client.request("get", "/reminder-settings", { token, signal });

export const saveReminderSettings = (settings: { email_enabled: boolean; offsets_days: number[] }, token: string, client: Client = api) =>
  client.request("put", "/reminder-settings", { token, body: settings });

/** The checklist after one item changed, with the counts kept in step. */
export function withTick(list: Checklist, item: ChecklistItem): Checklist {
  const items = list.items.map((i) => (i.key === item.key ? item : i));
  return { ...list, items, done: items.filter((i) => i.done).length };
}

/** Applications by status group for the tracker: open ones first, then the finished ones. */
const OPEN: ApplicationStatus[] = ["shortlisted", "preparing", "submitted"];
export function groupApplications(apps: Application[]): { open: Application[]; closed: Application[] } {
  const order = (a: Application) => OPEN.indexOf(a.status);
  const open = apps.filter((a) => OPEN.includes(a.status)).sort((a, b) => order(b) - order(a) || a.programme.name.localeCompare(b.programme.name));
  const closed = apps.filter((a) => !OPEN.includes(a.status)).sort((a, b) => a.programme.name.localeCompare(b.programme.name));
  return { open, closed };
}
