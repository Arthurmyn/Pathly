"""Knowledge chunks from Verified records (DIP-47). Pure Python: no database, no clock.

A chunk is one plain sentence about one record, for example

    MSc Data Science (Example University). Standard entry: IELTS at least 6.5, no section below 6.

It is made only from a record that is Verified today (`effective_status`: Tier 1 source, and
not past its validity window, explicit or default), and carries the record's source, the day it
was verified and its last valid day. The text is a pure function of the record, so a chunk can be
checked later against the live record: if the record changed, the chunk no longer matches it and
must not be used (see `is_current`).
"""

from dataclasses import dataclass
from datetime import date
from typing import Optional, Union

from app.domain.freshness import deadline_valid_until, is_expired, requirement_valid_until
from app.domain.matching.describe import rule_text
from app.domain.records import DataStatus, Deadline, Requirement

REQUIREMENT, DEADLINE = "requirement", "deadline"

_DEADLINE_PHRASE = {"lte": "by", "eq": "on", "gte": "not before"}


@dataclass(frozen=True)
class ChunkDraft:
    kind: str  # requirement or deadline
    record_id: int
    source_id: int
    body: str
    verified_at: date
    valid_until: Optional[date]


def _day(value: date) -> str:
    return "%d %s" % (value.day, value.strftime("%B %Y"))


def chunk_text(subject: str, record: Union[Requirement, Deadline]) -> str:
    """The sentence for a record. `subject` names the programme, for example
    "MSc Data Science (Example University)". Needs a value: not for a Missing record."""
    if isinstance(record, Requirement):
        rule = rule_text(record)
        return "%s. %s: %s." % (subject, record.pathway, rule)
    return "%s. %s: %s, %s %s." % (
        subject,
        record.pathway,
        record.label,
        _DEADLINE_PHRASE.get(record.operator, "on"),
        _day(record.due_date),
    )


def last_valid_day(record: Union[Requirement, Deadline]) -> Optional[date]:
    """The last day the record may be used: its `valid_until`, or the default window (180 days
    after verification for a requirement, the end of the admission cycle for a deadline)."""
    if isinstance(record, Requirement):
        return requirement_valid_until(record.verified_at, record.valid_until)
    return deadline_valid_until(record.due_date, record.valid_until)


def is_usable(record: Union[Requirement, Deadline], today: date) -> bool:
    """Verified today by the status rules and still inside its validity window."""
    return (
        record.effective_status(today) is DataStatus.VERIFIED
        and record.verified_at is not None
        and not is_expired(last_valid_day(record), today)
    )


def build_chunk(
    kind: str,
    record_id: int,
    source_id: int,
    subject: str,
    record: Union[Requirement, Deadline],
    today: date,
) -> Optional[ChunkDraft]:
    """The chunk for a record, or None unless the record is Verified today."""
    if not is_usable(record, today):
        return None
    return ChunkDraft(
        kind,
        record_id,
        source_id,
        chunk_text(subject, record),
        record.verified_at,
        last_valid_day(record),
    )


def is_current(stored_body: str, subject: str, record: Union[Requirement, Deadline]) -> bool:
    """True when a stored chunk still says what the live record says."""
    return stored_body == chunk_text(subject, record)


def current_status(record: Union[Requirement, Deadline], today: date) -> DataStatus:
    """The status of a record today: as `effective_status`, except that a Verified record past its
    validity window (explicit or default) counts as Stale."""
    status = record.effective_status(today)
    if status is DataStatus.VERIFIED and is_expired(last_valid_day(record), today):
        return DataStatus.STALE
    return status
