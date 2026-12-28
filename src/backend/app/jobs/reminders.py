"""Scheduled job: e-mail reminders before deadlines and task dates (DIP-43).

Run once a day, after the freshness job (so records that expired are Stale before they are read):

    python -m app.jobs.reminders                       # today, intervals from REMINDER_OFFSETS_DAYS
    python -m app.jobs.reminders --today 2027-01-05    # as if it were that day
    python -m app.jobs.reminders --offsets 14,7,1      # other intervals
    python -m app.jobs.reminders --dry-run             # report only; send and record nothing

Intervals are days before the date (default 7,3,1; env REMINDER_OFFSETS_DAYS). The rules are in
app/domain/reminders.py. This module finds the items and sends one e-mail per application:

- Deadlines of the programme whose record is Verified today (`effective_status`, so one past its
  validity is not) and whose operator is lte (by this date) or eq (on this date).
- Tasks of the current roadmap that are not done and have a date, when the roadmap's deadline is
  Verified today. A task without a date is "to verify" and is never reminded about.
- Only for applications still open (shortlisted or preparing) of applicant accounts that have not
  switched e-mail reminders off; their saved intervals (`reminder_settings`) replace the job's.

Each reminder is recorded in `reminders` in the same transaction as its send, so running the job
twice on one day sends nothing the second time, and a failed send is retried by the next run.
"""

import argparse
import logging
import os
import sys
from dataclasses import dataclass, field
from datetime import date
from typing import Iterable, List, Optional, Set, Tuple

import psycopg
from psycopg.rows import dict_row

from app.domain.records import DataStatus
from app.domain.reminders import DEADLINE, TASK, Item, compose, due_reminders, parse_offsets
from app.repositories.records import deadline_record
from app.services.email import Email, EmailError, EmailSender, sender_from_env

log = logging.getLogger("pathly.jobs.reminders")

DEFAULT_OFFSETS = "7,3,1"
OPEN_STATUSES = ("shortlisted", "preparing")


@dataclass
class ReminderReport:
    applications_checked: int = 0
    emails_sent: int = 0
    reminders_sent: int = 0
    failed: List[int] = field(default_factory=list)  # application ids whose e-mail failed


def _applications(conn: psycopg.Connection) -> List[dict]:
    return conn.execute(
        "SELECT a.id, a.programme_id, p.name AS programme, u.email, rs.offsets_days "
        "FROM applications a JOIN users u ON u.id = a.user_id "
        "JOIN programmes p ON p.id = a.programme_id "
        "LEFT JOIN reminder_settings rs ON rs.user_id = u.id "
        "WHERE a.status = ANY(%s) AND u.role = 'applicant' "
        "AND COALESCE(rs.email_enabled, true) ORDER BY a.id",
        (list(OPEN_STATUSES),),
    ).fetchall()


def _deadline_items(conn: psycopg.Connection, programme_id: int, today: date) -> List[Item]:
    rows = conn.execute(
        "SELECT d.*, s.url, s.title AS source_title, s.tier FROM deadlines d "
        "JOIN sources s ON s.id = d.source_id WHERE d.programme_id = %s "
        "AND d.operator IN ('lte', 'eq') AND d.due_date IS NOT NULL ORDER BY d.id",
        (programme_id,),
    ).fetchall()
    items = []
    for row in rows:
        row["title"] = row["source_title"]  # deadline_record reads the source's `title`
        record = deadline_record(row)
        if record.effective_status(today) is not DataStatus.VERIFIED:
            continue  # an unverified date is not a fact: no reminder
        detail = "Verified on %s. Source: %s" % (row["verified_at"].isoformat(), row["url"])
        items.append(
            Item(DEADLINE, "deadline-%d" % row["id"], row["label"], row["due_date"], detail)
        )
    return items


def _task_items(conn: psycopg.Connection, application_id: int, today: date) -> List[Item]:
    rows = conn.execute(
        "SELECT t.key AS task_key, t.title AS task_title, t.due_date AS task_due, d.*, s.url, "
        "s.title AS source_title, s.tier "
        "FROM roadmaps r JOIN roadmap_tasks t ON t.roadmap_id = r.id "
        "JOIN deadlines d ON d.id = r.deadline_id JOIN sources s ON s.id = d.source_id "
        "WHERE r.application_id = %s AND r.is_current AND NOT t.done AND t.due_date IS NOT NULL "
        "AND t.key IS NOT NULL ORDER BY t.id",
        (application_id,),
    ).fetchall()
    items = []
    for row in rows:
        record = deadline_record({**row, "title": row["source_title"]})
        if record.effective_status(today) is not DataStatus.VERIFIED:
            continue  # the roadmap was dated from a deadline that is not verified any more
        items.append(Item(TASK, "task-" + row["task_key"], row["task_title"], row["task_due"]))
    return items


def _sent(conn: psycopg.Connection, application_id: int) -> Set[Tuple[str, date, int]]:
    rows = conn.execute(
        "SELECT subject_key, due_date, offset_days FROM reminders WHERE application_id = %s",
        (application_id,),
    ).fetchall()
    return {(r["subject_key"], r["due_date"], r["offset_days"]) for r in rows}


def run(
    conn: psycopg.Connection,
    today: date,
    sender: EmailSender,
    offsets: Iterable[int],
    dry_run: bool = False,
) -> ReminderReport:
    offsets = tuple(offsets)
    report = ReminderReport()
    for app in _applications(conn):
        report.applications_checked += 1
        items = _deadline_items(conn, app["programme_id"], today) + _task_items(
            conn, app["id"], today
        )
        # the applicant's own intervals (reminder settings) win over the job's
        mine = tuple(sorted(app["offsets_days"])) if app["offsets_days"] else offsets
        reminders = due_reminders(items, today, mine, _sent(conn, app["id"]))
        if not reminders:
            continue
        if dry_run:
            report.reminders_sent += len(reminders)
            report.emails_sent += 1
            continue
        subject, body = compose(app["programme"], reminders)
        try:
            # Recording and sending are one unit: if the send fails nothing is recorded.
            with conn.transaction():
                conn.cursor().executemany(
                    "INSERT INTO reminders "
                    "(application_id, kind, subject_key, due_date, offset_days, sent_on) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    [
                        (app["id"], r.item.kind, r.item.key, r.item.due_date, r.offset_days, today)
                        for r in reminders
                    ],
                )
                sender.send(Email(app["email"], subject, body))
        except EmailError as error:
            log.warning("Reminder e-mail for application %s failed: %s", app["id"], error)
            report.failed.append(app["id"])
            continue
        report.emails_sent += 1
        report.reminders_sent += len(reminders)
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--today", type=date.fromisoformat, default=None, help="YYYY-MM-DD")
    parser.add_argument("--offsets", default=None, help="days before the date, e.g. 7,3,1")
    parser.add_argument("--dry-run", action="store_true", help="send and record nothing")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        log.error("Set DATABASE_URL")
        return 2
    try:
        offsets = parse_offsets(
            args.offsets or os.environ.get("REMINDER_OFFSETS_DAYS", DEFAULT_OFFSETS)
        )
        sender = sender_from_env(os.environ)
    except ValueError as error:
        log.error("%s", error)
        return 2
    today = args.today or date.today()
    with psycopg.connect(database_url, autocommit=True, row_factory=dict_row) as conn:
        report = run(conn, today, sender, offsets, args.dry_run)
    log.info(
        "Reminders on %s%s: %d applications checked, %d e-mails, %d reminders, %d failed",
        today.isoformat(),
        " (dry run)" if args.dry_run else "",
        report.applications_checked,
        report.emails_sent,
        report.reminders_sent,
        len(report.failed),
    )
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
