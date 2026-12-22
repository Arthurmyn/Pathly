"""Knowledge chunks (DIP-47): build them from Verified records and retrieve them.

`sync` makes the built chunks match the records: a Verified record (see app/domain/knowledge.py)
gets one chunk, written or rewritten when its text or dates changed; a record that is Stale,
Unverified, Missing or in Conflict, or that no longer exists, has its chunk deleted.

`search` is the only retrieval the advisor may use. It runs PostgreSQL full-text search over the
built chunks and then checks every candidate against the LIVE record on the day of the question:
the record must be Verified today and inside its validity window, and the chunk must still say what
the record says. So a chunk that has not been synced yet after a status change, or after the record
expired, is still never returned. Hand-made chunks (not linked to a record) cannot be checked and
are not returned.
"""

from dataclasses import dataclass
from datetime import date
from typing import Dict, List, Optional, Sequence, Tuple

import psycopg

from app.domain.guardrails import Notice
from app.domain.knowledge import (
    DEADLINE,
    REQUIREMENT,
    ChunkDraft,
    build_chunk,
    current_status,
    last_valid_day,
    is_current,
    is_usable,
)
from app.domain.records import DataStatus
from app.repositories.records import deadline_record, requirement_record

_SUBJECT = "p.name || ' (' || u.name || ')' AS subject, p.id AS programme"
_JOINS = (
    "JOIN sources s ON s.id = {t}.source_id JOIN programmes p ON p.id = {t}.programme_id "
    "JOIN universities u ON u.id = p.university_id"
)
_REQUIREMENTS = (
    "SELECT r.*, s.url, s.title, s.tier, "
    + _SUBJECT
    + " FROM requirements r "
    + _JOINS.format(t="r")
)
_DEADLINES = (
    "SELECT d.*, s.url, s.title, s.tier, " + _SUBJECT + " FROM deadlines d " + _JOINS.format(t="d")
)


@dataclass
class SyncReport:
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    removed: int = 0


@dataclass(frozen=True)
class Passage:
    """A retrieved chunk, with everything needed to cite it."""

    chunk_id: int
    text: str
    kind: str  # requirement or deadline
    record_kind: str  # the requirement's kind (gpa_min, ...) or "deadline"
    record_id: int
    programme_id: int
    source_url: str
    source_title: str
    source_tier: int
    verified_at: date
    valid_until: Optional[date]
    rank: float


def _live_records(conn: psycopg.Connection, programme_id: Optional[int]):
    where, params = (" WHERE p.id = %s", (programme_id,)) if programme_id else ("", ())
    for kind, query, make in (
        (REQUIREMENT, _REQUIREMENTS, requirement_record),
        (DEADLINE, _DEADLINES, deadline_record),
    ):
        for row in conn.execute(query + where + " ORDER BY 1", params).fetchall():
            yield kind, row["id"], row["programme"], row["source_id"], row["subject"], make(row)


def sync(conn: psycopg.Connection, today: date, programme_id: Optional[int] = None) -> SyncReport:
    """Bring the built chunks in line with the records on `today`, in one transaction."""
    report = SyncReport()
    with conn.transaction():
        existing: Dict[Tuple[str, int], dict] = {}
        for row in conn.execute(
            "SELECT id, requirement_id, deadline_id, programme_id, source_id, body, verified_at, "
            "valid_until FROM knowledge_chunks WHERE built "
            "AND (%s::bigint IS NULL OR programme_id = %s)",
            (programme_id, programme_id),
        ).fetchall():
            if row["requirement_id"] is not None:
                existing[(REQUIREMENT, row["requirement_id"])] = row
            elif row["deadline_id"] is not None:
                existing[(DEADLINE, row["deadline_id"])] = row
            else:  # its record was deleted
                existing[("orphan", row["id"])] = row

        keep = set()
        for kind, record_id, programme, source_id, subject, record in _live_records(
            conn, programme_id
        ):
            draft = build_chunk(kind, record_id, source_id, subject, record, today)
            if draft is None:
                continue
            keep.add((kind, record_id))
            found = existing.get((kind, record_id))
            if found is None:
                _insert(conn, draft, programme)
                report.created += 1
            elif _differs(found, draft):
                _update(conn, found["id"], draft)
                report.updated += 1
            else:
                report.unchanged += 1
        for key, row in existing.items():
            if key not in keep:
                conn.execute("DELETE FROM knowledge_chunks WHERE id = %s", (row["id"],))
                report.removed += 1
    return report


def _differs(row: dict, draft: ChunkDraft) -> bool:
    return (
        row["body"] != draft.body
        or row["source_id"] != draft.source_id
        or row["verified_at"] != draft.verified_at
        or row["valid_until"] != draft.valid_until
    )


def _insert(conn: psycopg.Connection, draft: ChunkDraft, programme_id: int) -> None:
    conn.execute(
        "INSERT INTO knowledge_chunks (source_id, programme_id, requirement_id, deadline_id, "
        "body, status, verified_at, valid_until, built) "
        "VALUES (%s, %s, %s, %s, %s, 'verified', %s, %s, true)",
        (
            draft.source_id,
            programme_id,
            draft.record_id if draft.kind == REQUIREMENT else None,
            draft.record_id if draft.kind == DEADLINE else None,
            draft.body,
            draft.verified_at,
            draft.valid_until,
        ),
    )


def _update(conn: psycopg.Connection, chunk_id: int, draft: ChunkDraft) -> None:
    conn.execute(
        "UPDATE knowledge_chunks SET source_id = %s, body = %s, status = 'verified', "
        "verified_at = %s, valid_until = %s WHERE id = %s",
        (draft.source_id, draft.body, draft.verified_at, draft.valid_until, chunk_id),
    )


def unusable_records(
    conn: psycopg.Connection,
    today: date,
    programme_id: int,
    record_kinds: Optional[Sequence[str]] = None,
) -> List[Notice]:
    """The programme's records that are Stale or in Conflict today (a Verified record past its
    window counts as Stale), narrowed to `record_kinds` as in `search`. The advisor states these
    statuses instead of answering from them."""
    wanted = set(record_kinds or ())
    notices = []
    for kind, _id, _programme, _source, _subject, record in _live_records(conn, programme_id):
        record_kind = record.kind if kind == REQUIREMENT else DEADLINE
        if wanted and record_kind not in wanted:
            continue
        status = current_status(record, today)
        if status not in (DataStatus.STALE, DataStatus.CONFLICT):
            continue
        notices.append(
            Notice(
                kind=kind,
                record_kind=record_kind,
                label="%s (%s)" % (record.label, record.pathway),
                status=status.value,
                verified_at=record.verified_at,
                valid_until=last_valid_day(record),
                conflict_note=record.conflict_note,
                source_url=record.source.url,
                source_title=record.source.title,
            )
        )
    return notices


def search(
    conn: psycopg.Connection,
    query: str,
    today: date,
    programme_id: Optional[int] = None,
    limit: int = 5,
    record_kinds: Optional[Sequence[str]] = None,
) -> List[Passage]:
    """The best passages for a question, best first; only from Verified records inside their
    validity window on `today`. `record_kinds` narrows the search to those requirement kinds
    (for example "gpa_min") and to deadlines when "deadline" is listed. An empty or stop-word-only
    question returns nothing."""
    if limit < 1 or not query.strip():
        return []
    kinds = list(record_kinds) if record_kinds else None
    candidates = conn.execute(
        "SELECT c.id, c.body, c.source_id, c.programme_id, c.requirement_id, c.deadline_id, "
        "c.verified_at, c.valid_until, ts_rank_cd(c.search, q.query) AS rank, "
        "s.url, s.title, s.tier, p.name || ' (' || u.name || ')' AS subject, "
        "rq.kind AS requirement_kind "
        "FROM knowledge_chunks c JOIN sources s ON s.id = c.source_id "
        "JOIN programmes p ON p.id = c.programme_id JOIN universities u ON u.id = p.university_id "
        "LEFT JOIN requirements rq ON rq.id = c.requirement_id, "
        "websearch_to_tsquery('english', %s) AS q(query) "
        "WHERE c.built AND c.status = 'verified' AND c.search @@ q.query "
        "AND (c.valid_until IS NULL OR c.valid_until >= %s) "
        "AND (%s::bigint IS NULL OR c.programme_id = %s) "
        "AND (c.requirement_id IS NOT NULL OR c.deadline_id IS NOT NULL) "
        "AND (%s::text[] IS NULL OR (c.deadline_id IS NOT NULL AND 'deadline' = ANY(%s)) "
        "OR rq.kind = ANY(%s)) "
        "ORDER BY rank DESC, c.id",
        (query, today, programme_id, programme_id, kinds, kinds, kinds),
    ).fetchall()
    found: List[Passage] = []
    for row in candidates:
        if row["requirement_id"] is not None:
            kind, record_id, table, make = (
                REQUIREMENT,
                row["requirement_id"],
                "requirements",
                requirement_record,
            )
        else:
            kind, record_id, table, make = (
                DEADLINE,
                row["deadline_id"],
                "deadlines",
                deadline_record,
            )
        live = conn.execute(
            "SELECT t.*, s.url, s.title, s.tier FROM " + table + " t "
            "JOIN sources s ON s.id = t.source_id WHERE t.id = %s",
            (record_id,),
        ).fetchone()
        if live is None:
            continue
        record = make(live)
        # The live record decides: Verified today, inside its window, and the chunk says the same.
        if not is_usable(record, today) or not is_current(row["body"], row["subject"], record):
            continue
        if live["source_id"] != row["source_id"]:
            continue
        found.append(
            Passage(
                chunk_id=row["id"],
                text=row["body"],
                kind=kind,
                record_kind=row["requirement_kind"] if kind == REQUIREMENT else "deadline",
                record_id=record_id,
                programme_id=row["programme_id"],
                source_url=row["url"],
                source_title=row["title"],
                source_tier=row["tier"],
                verified_at=row["verified_at"],
                valid_until=row["valid_until"],
                rank=float(row["rank"]),
            )
        )
        if len(found) == limit:
            break
    return found
