"""Applications of one applicant (DIP-42): the shortlist, status changes and the checklist.

Every function takes the signed-in user's id and touches only that user's applications: another
applicant's application is reported as not found, never as forbidden, so ids reveal nothing.
"""

from datetime import date, datetime
from typing import Dict, List, Optional, Sequence

import psycopg

from app.domain import applications as rules
from app.domain.eligibility import Profile
from app.repositories.profiles import ProfileRepository, to_domain
from app.repositories.records import requirement_record
from app.schemas.applications import (
    ApplicationOut,
    ChecklistItemOut,
    ChecklistOut,
    ProgrammeSummary,
)
from app.services.eligibility import recompute_for_user


class NotFound(LookupError):
    """No such application (or programme, or checklist item) for this applicant."""


class AlreadyShortlisted(Exception):
    def __init__(self, application_id: int):
        super().__init__("The programme is already in the shortlist")
        self.application_id = application_id


_SELECT = (
    "SELECT a.id, a.status, a.status_changed_at, a.created_at, p.id AS programme_id, p.slug, "
    "p.name, p.level, p.official_url, u.name AS university, u.country "
    "FROM applications a JOIN programmes p ON p.id = a.programme_id "
    "JOIN universities u ON u.id = p.university_id "
)


def _out(row: dict) -> ApplicationOut:
    return ApplicationOut(
        id=row["id"],
        status=row["status"],
        status_changed_at=row["status_changed_at"],
        created_at=row["created_at"],
        next_statuses=rules.next_statuses(row["status"]),
        programme=ProgrammeSummary(
            id=row["programme_id"],
            slug=row["slug"],
            name=row["name"],
            level=row["level"],
            university=row["university"],
            country=row["country"],
            official_url=row["official_url"],
        ),
    )


def _row(conn: psycopg.Connection, user_id: int, application_id: int) -> dict:
    row = conn.execute(
        _SELECT + "WHERE a.id = %s AND a.user_id = %s", (application_id, user_id)
    ).fetchone()
    if row is None:
        raise NotFound("Application not found")
    return row


def create(
    conn: psycopg.Connection, user_id: int, programme_id: int, today: date
) -> ApplicationOut:
    """Shortlist a programme. The eligibility results of the applicant are recomputed, so the new
    application has its results at once (the roadmap is built on its first read)."""
    if conn.execute("SELECT 1 FROM programmes WHERE id = %s", (programme_id,)).fetchone() is None:
        raise NotFound("Programme not found")
    created = conn.execute(
        "INSERT INTO applications (user_id, programme_id) VALUES (%s, %s) "
        "ON CONFLICT (user_id, programme_id) DO NOTHING RETURNING id",
        (user_id, programme_id),
    ).fetchone()
    if created is None:
        existing = conn.execute(
            "SELECT id FROM applications WHERE user_id = %s AND programme_id = %s",
            (user_id, programme_id),
        ).fetchone()
        raise AlreadyShortlisted(existing["id"])
    saved = ProfileRepository(conn).get(user_id)
    recompute_for_user(conn, user_id, to_domain(saved) if saved else Profile(), today)
    return _out(_row(conn, user_id, created["id"]))


def list_for(
    conn: psycopg.Connection, user_id: int, statuses: Optional[Sequence[str]] = None
) -> List[ApplicationOut]:
    """The applicant's applications, newest first; `statuses` keeps only those statuses."""
    rows = conn.execute(
        _SELECT + "WHERE a.user_id = %s AND (%s::text[] IS NULL OR a.status = ANY(%s::text[])) "
        "ORDER BY a.created_at DESC, a.id DESC",
        (user_id, list(statuses) if statuses else None, list(statuses) if statuses else None),
    ).fetchall()
    return [_out(r) for r in rows]


def get(conn: psycopg.Connection, user_id: int, application_id: int) -> ApplicationOut:
    return _out(_row(conn, user_id, application_id))


def change_status(
    conn: psycopg.Connection, user_id: int, application_id: int, new: str
) -> ApplicationOut:
    """Move the application to `new` if the transition is allowed (rules.TRANSITIONS).

    The row is locked first, so two changes at the same moment are applied one after the other
    and each is checked against the status the other left. Asking for the current status
    changes nothing and is not an error."""
    locked = conn.execute(
        "SELECT status FROM applications WHERE id = %s AND user_id = %s FOR UPDATE",
        (application_id, user_id),
    ).fetchone()
    if locked is None:
        raise NotFound("Application not found")
    if locked["status"] != new:
        rules.check_transition(locked["status"], new)
        conn.execute(
            "UPDATE applications SET status = %s, status_changed_at = now() WHERE id = %s",
            (new, application_id),
        )
    return _out(_row(conn, user_id, application_id))


def delete(conn: psycopg.Connection, user_id: int, application_id: int) -> None:
    """Remove the programme from the shortlist, with its results, roadmap and checklist ticks."""
    gone = conn.execute(
        "DELETE FROM applications WHERE id = %s AND user_id = %s RETURNING id",
        (application_id, user_id),
    ).fetchone()
    if gone is None:
        raise NotFound("Application not found")


# --- checklist ----------------------------------------------------------------------------------


def _ticks(conn: psycopg.Connection, application_id: int) -> Dict[str, datetime]:
    rows = conn.execute(
        "SELECT item_key, done_at FROM application_checklist_ticks WHERE application_id = %s",
        (application_id,),
    ).fetchall()
    return {r["item_key"]: r["done_at"] for r in rows}


def _items(
    conn: psycopg.Connection, application: dict, today: date, pathway: Optional[str]
) -> List[rules.ChecklistItem]:
    rows = conn.execute(
        "SELECT r.*, s.url, s.title, s.tier FROM requirements r "
        "JOIN sources s ON s.id = r.source_id "
        "WHERE r.programme_id = %s AND (%s::text IS NULL OR r.pathway = %s) "
        "ORDER BY r.pathway, r.id",
        (application["programme_id"], pathway, pathway),
    ).fetchall()
    sourced = [rules.SourcedRequirement(r["id"], requirement_record(r), r["url"]) for r in rows]
    return rules.build_checklist(sourced, _ticks(conn, application["id"]), today)


def _item_out(item: rules.ChecklistItem) -> ChecklistItemOut:
    return ChecklistItemOut(**item.__dict__)


def checklist(
    conn: psycopg.Connection,
    user_id: int,
    application_id: int,
    today: date,
    pathway: Optional[str] = None,
) -> ChecklistOut:
    application = _row(conn, user_id, application_id)
    items = _items(conn, application, today, pathway)
    return ChecklistOut(
        application_id=application["id"],
        programme_id=application["programme_id"],
        pathway=pathway,
        total=len(items),
        done=sum(1 for i in items if i.done),
        items=[_item_out(i) for i in items],
    )


def tick(
    conn: psycopg.Connection,
    user_id: int,
    application_id: int,
    key: str,
    done: bool,
    today: date,
) -> ChecklistItemOut:
    """Mark one checklist item done or not done. Only keys of the current checklist are taken."""
    application = _row(conn, user_id, application_id)
    item = next((i for i in _items(conn, application, today, None) if i.key == key), None)
    if item is None:
        raise NotFound("Checklist item not found")
    if done:
        conn.execute(
            "INSERT INTO application_checklist_ticks (application_id, item_key) VALUES (%s, %s) "
            "ON CONFLICT (application_id, item_key) DO NOTHING",
            (application_id, key),
        )
    else:
        conn.execute(
            "DELETE FROM application_checklist_ticks WHERE application_id = %s AND item_key = %s",
            (application_id, key),
        )
    updated = next(i for i in _items(conn, application, today, None) if i.key == key)
    return _item_out(updated)
