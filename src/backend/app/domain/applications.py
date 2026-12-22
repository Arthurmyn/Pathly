"""Applications (DIP-42): the status an applicant gives a programme, and its checklist.

Pure Python: no database, no web framework, no clock (the day is an argument).

Statuses follow the applicant's own steps. Pathly does not submit applications, so "submitted",
"accepted" and so on are what the applicant reports:

    shortlisted -> preparing -> submitted -> accepted -> enrolled
                                          -> rejected
    any open status -> withdrawn; withdrawn or rejected -> shortlisted (try again)

The checklist is built from the programme's requirements each time it is read, so it always
reflects them: one item per requirement (documents_ready requirements become document items),
then the standard documents every application needs (the same list the roadmap uses). A
requirement whose record is not Verified today is still listed, marked `to_verify`: the
applicant should not rely on it until it is confirmed.
"""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Dict, FrozenSet, List, Mapping, Optional, Sequence, Tuple

from app.domain.matching.describe import rule_text, verification_text
from app.domain.records import DataStatus, Requirement
from app.domain.roadmap import STANDARD_DOCUMENTS

STATUSES: Tuple[str, ...] = (
    "shortlisted",
    "preparing",
    "submitted",
    "accepted",
    "rejected",
    "withdrawn",
    "enrolled",
)

TRANSITIONS: Dict[str, FrozenSet[str]] = {
    "shortlisted": frozenset({"preparing", "withdrawn"}),
    "preparing": frozenset({"shortlisted", "submitted", "withdrawn"}),
    "submitted": frozenset({"accepted", "rejected", "withdrawn"}),
    "accepted": frozenset({"enrolled", "withdrawn"}),
    "rejected": frozenset({"shortlisted"}),
    "withdrawn": frozenset({"shortlisted"}),
    "enrolled": frozenset(),
}


class TransitionError(ValueError):
    """The status cannot change this way; the message is safe to show."""


def check_transition(current: str, new: str) -> None:
    """Raise TransitionError unless `current` may become `new`. The same status is refused here;
    callers that treat it as "no change" check for it first."""
    if current not in TRANSITIONS or new not in TRANSITIONS:
        raise TransitionError("Unknown status")
    if new not in TRANSITIONS[current]:
        allowed = ", ".join(sorted(TRANSITIONS[current])) or "none, it is final"
        raise TransitionError(
            "An application that is %s cannot become %s (allowed: %s)" % (current, new, allowed)
        )


def next_statuses(current: str) -> List[str]:
    """The statuses `current` may change to, in the order of STATUSES."""
    return [s for s in STATUSES if s in TRANSITIONS.get(current, frozenset())]


# --- checklist ----------------------------------------------------------------------------------

STANDARD_DOCUMENT_DETAIL = "Every application needs it."


@dataclass(frozen=True)
class SourcedRequirement:
    """A requirement as stored: its id, the domain record and the address of its source."""

    requirement_id: int
    requirement: Requirement
    source_url: Optional[str]


@dataclass(frozen=True)
class ChecklistItem:
    key: str
    kind: str  # "requirement" or "document"
    label: str
    detail: str
    requirement_id: Optional[int]
    requirement_kind: Optional[str]
    pathway: Optional[str]
    data_status: Optional[str]  # the record's status today; None for a standard document
    to_verify: bool
    verification: Optional[str]
    source_url: Optional[str]
    done: bool
    done_at: Optional[datetime]


def requirement_key(requirement_id: int) -> str:
    return "req-%d" % requirement_id


def build_checklist(
    requirements: Sequence[SourcedRequirement],
    ticks: Mapping[str, datetime],
    today: date,
) -> List[ChecklistItem]:
    """Requirement items, then the programme's document items, then the standard documents.

    `ticks` maps an item key to when it was ticked; a key that names no item is ignored (the
    requirement may have been removed since)."""
    rules: List[ChecklistItem] = []
    documents: List[ChecklistItem] = []
    for row in requirements:
        record, key = row.requirement, requirement_key(row.requirement_id)
        status = record.effective_status(today)
        is_document = record.kind == "documents_ready"
        item = ChecklistItem(
            key=key,
            kind="document" if is_document else "requirement",
            label=record.label,
            detail=rule_text(record),
            requirement_id=row.requirement_id,
            requirement_kind=record.kind,
            pathway=record.pathway,
            data_status=status.value,
            to_verify=status is not DataStatus.VERIFIED,
            verification=verification_text(record, status),
            source_url=row.source_url,
            done=key in ticks,
            done_at=ticks.get(key),
        )
        (documents if is_document else rules).append(item)
    standard = [
        ChecklistItem(
            key=key,
            kind="document",
            label=title,
            detail=STANDARD_DOCUMENT_DETAIL,
            requirement_id=None,
            requirement_kind=None,
            pathway=None,
            data_status=None,
            to_verify=False,
            verification=None,
            source_url=None,
            done=key in ticks,
            done_at=ticks.get(key),
        )
        for key, title, _ in STANDARD_DOCUMENTS
    ]
    return rules + documents + standard


def standard_document_keys() -> FrozenSet[str]:
    return frozenset(key for key, _, _ in STANDARD_DOCUMENTS)
