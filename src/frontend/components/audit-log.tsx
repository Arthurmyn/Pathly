import { EmptyState, LinkButton, PageHeader } from "./ui";

/**
 * The verification log is kept per record by the API (`GET /admin/requirements/{id}/log`): who
 * changed the status, when, from what to what and why. There is no endpoint for one log of every
 * record yet, so this page points to where each log is shown.
 */
export function AuditLog() {
  return (
    <div>
      <PageHeader title="Audit log" subtitle="Every status change: who, when, from, to and why (FR-06)." />
      <EmptyState
        title="The log is shown on each record"
        action={
          <div className="flex flex-wrap justify-center gap-2">
            <LinkButton href="/admin/queue">Verification queue</LinkButton>
            <LinkButton href="/admin/programmes" variant="secondary">Programmes</LinkButton>
          </div>
        }
      >
        Open a requirement from the queue or from its programme to see its verification log. A combined log of all records is not available yet.
      </EmptyState>
    </div>
  );
}
