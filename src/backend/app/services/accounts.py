"""Account deletion (DIP-52): an applicant deletes their account and every piece of their data.

Deleting the `users` row is the whole operation: every table that holds an applicant's data
references the account, directly or through an application, a draft, a roadmap or a
conversation, with ON DELETE CASCADE. So the profile, applications with their checklist ticks,
eligibility results, roadmaps, tasks and reminders, onboarding drafts and extractions, and the
advisor chat history go in the same statement, in one transaction, or not at all.
`tests/backend/test_account_deletion.py` checks the schema keeps that true for new tables.

What is not in the database holds nothing to delete: logs carry neither e-mail addresses,
questions nor profile values (the access log has the route template, the model call log has no
prompt or reply), and the advisor's rate-limit counter is an in-memory entry by account id that
expires after a minute. Administrator accounts are not deleted here: the verification log keeps
who changed a record (ON DELETE RESTRICT).
"""

import psycopg

DELETABLE_ROLE = "applicant"


class AccountNotFound(LookupError):
    """No applicant account with this id (already deleted, or an administrator)."""


def delete_account(conn: psycopg.Connection, user_id: int) -> None:
    """Delete the applicant account and, by cascade, all of its data."""
    with conn.transaction():
        deleted = conn.execute(
            "DELETE FROM users WHERE id = %s AND role = %s RETURNING id",
            (user_id, DELETABLE_ROLE),
        ).fetchone()
    if deleted is None:
        raise AccountNotFound(user_id)
