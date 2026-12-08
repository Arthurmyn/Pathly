"""Read access for the administrator's verification queue and the history of one requirement."""

from datetime import date, datetime
from typing import Any, Dict, List, Optional

import psycopg
from pydantic import BaseModel

from app.domain.records import DataStatus, Requirement, Source

# Statuses that put a record in a queue, in the order the queues are shown (as in the demo).
QUEUE_STATUSES = (
    DataStatus.CONFLICT,
    DataStatus.STALE,
    DataStatus.MISSING,
    DataStatus.UNVERIFIED,
)


class QueueSource(BaseModel):
    id: int
    url: str
    title: str
    tier: int


class QueueItem(BaseModel):
    requirement_id: int
    programme_slug: str
    programme_name: str
    university: str
    kind: str
    label: str
    pathway: str
    # The status on the day of the request: a Verified record past its validity date, or without
    # a Tier 1 source, is already Stale or Unverified here, even before the daily job runs.
    status: DataStatus
    stored_status: DataStatus
    value: Any = None
    verified_at: Optional[date] = None
    valid_until: Optional[date] = None
    conflict_note: Optional[str] = None
    # The source page changed since the record was verified (DIP-31).
    source_changed: bool
    source: QueueSource


class LogEntry(BaseModel):
    id: int
    requirement_id: int
    actor: str
    admin_id: Optional[int] = None
    admin_email: Optional[str] = None
    from_status: DataStatus
    to_status: DataStatus
    note: Optional[str] = None
    at: datetime


class VerificationQueueRepository:
    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def items(self, today: date) -> List[QueueItem]:
        """Every record that cannot be used as a fact on `today`, queue by queue.

        The status comes from the domain rules (`Requirement.effective_status`), so the queue
        and the eligibility code can never disagree about what is usable.
        """
        rows = self._conn.execute(
            "SELECT r.id, p.slug, p.name AS programme_name, u.name AS university, r.kind, "
            "r.label, r.operator, r.pathway, r.status, r.value, r.test, r.section_min, r.unit, "
            "r.verified_at, r.valid_until, r.conflict_note, r.source_changed_at, "
            "s.id AS source_id, s.url, s.title, s.tier "
            "FROM requirements r "
            "JOIN programmes p ON p.id = r.programme_id "
            "JOIN universities u ON u.id = p.university_id "
            "JOIN sources s ON s.id = r.source_id "
            "ORDER BY r.id"
        ).fetchall()
        items = []
        for row in rows:
            record = Requirement(
                kind=row["kind"],
                label=row["label"],
                operator=row["operator"],
                value=row["value"],
                pathway=row["pathway"],
                status=row["status"],
                source=Source(row["url"], row["title"], row["tier"]),
                verified_at=row["verified_at"],
                valid_until=row["valid_until"],
                conflict_note=row["conflict_note"],
                test=row["test"],
                section_min=row["section_min"],
                unit=row["unit"],
            )
            status = record.effective_status(today)
            if status is DataStatus.VERIFIED:
                continue
            items.append(
                QueueItem(
                    requirement_id=row["id"],
                    programme_slug=row["slug"],
                    programme_name=row["programme_name"],
                    university=row["university"],
                    kind=row["kind"],
                    label=row["label"],
                    pathway=row["pathway"],
                    status=status,
                    stored_status=record.status,
                    value=row["value"],
                    verified_at=row["verified_at"],
                    valid_until=row["valid_until"],
                    conflict_note=row["conflict_note"],
                    source_changed=row["source_changed_at"] is not None,
                    source=QueueSource(
                        id=row["source_id"], url=row["url"], title=row["title"], tier=row["tier"]
                    ),
                )
            )
        order = {status: n for n, status in enumerate(QUEUE_STATUSES)}
        return sorted(items, key=lambda item: (order[item.status], item.requirement_id))

    def requirement_exists(self, requirement_id: int) -> bool:
        return (
            self._conn.execute(
                "SELECT 1 FROM requirements WHERE id = %s", (requirement_id,)
            ).fetchone()
            is not None
        )

    def history(self, requirement_id: int) -> List[LogEntry]:
        """Every logged change of one requirement, oldest first."""
        rows = self._conn.execute(
            "SELECT l.id, l.requirement_id, l.actor, l.admin_id, u.email AS admin_email, "
            "l.from_status, l.to_status, l.note, l.at "
            "FROM verification_log l LEFT JOIN users u ON u.id = l.admin_id "
            "WHERE l.requirement_id = %s ORDER BY l.at, l.id",
            (requirement_id,),
        ).fetchall()
        return [LogEntry(**row) for row in rows]


def counts(items: List[QueueItem]) -> Dict[str, int]:
    """How many records wait in each queue."""
    return {status.value: sum(1 for i in items if i.status is status) for status in QUEUE_STATUSES}
