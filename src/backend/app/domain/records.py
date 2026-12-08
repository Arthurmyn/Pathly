"""Requirement and Deadline: records of admission data with status rules (FR-07, NFR-05).

Plain Python, no database and no framework. The rules are the same as `effectiveStatus` in
src/frontend/lib/status.ts and the constraints in the `requirements` and `deadlines` tables:
- a record is usable only if it is Verified on the given day: its stored status is Verified, its
  source is Tier 1 and its validity date has not passed (the last valid day is `valid_until`);
- a Verified record whose validity date has passed is Stale; `expire(today)` makes that change;
- every other status (Unverified, Stale, Missing, Conflict) is never usable.

The records are immutable: `expire` returns the changed copy and leaves the original alone.
"""
from dataclasses import dataclass, replace
from datetime import date
from enum import Enum
from typing import Any, Optional

REQUIREMENT_KINDS = frozenset(
    {
        "degree_required",
        "gpa_min",
        "language_min",
        "exam_required",
        "work_experience_min",
        "documents_ready",
    }
)
REQUIREMENT_OPERATORS = frozenset({"gte", "lte", "eq", "in"})
DEADLINE_KINDS = frozenset({"application", "scholarship", "documents", "other"})
DEADLINE_OPERATORS = frozenset({"lte", "gte", "eq"})


class DataStatus(str, Enum):
    VERIFIED = "verified"
    UNVERIFIED = "unverified"
    STALE = "stale"
    MISSING = "missing"
    CONFLICT = "conflict"


@dataclass(frozen=True)
class Source:
    """Where a record comes from. Tier 1 is official; only Tier 1 can make a record Verified."""

    url: str
    title: str
    tier: int

    def __post_init__(self) -> None:
        if self.tier not in (1, 2, 3):
            raise ValueError("Source tier must be 1, 2 or 3")


class _StatusRules:
    """The behaviour shared by Requirement and Deadline. Needs the dataclass fields below."""

    def _check(self, kinds, operators, value_name: str, value: Any) -> None:
        # Frozen dataclass: assign through object.__setattr__ to turn "verified" into the enum.
        object.__setattr__(self, "status", DataStatus(self.status))
        if self.kind not in kinds:
            raise ValueError("Unknown kind: %r" % (self.kind,))
        if self.operator not in operators:
            raise ValueError("Unknown operator: %r" % (self.operator,))
        if not self.label.strip() or not self.pathway.strip():
            raise ValueError("label and pathway must not be blank")
        if (self.status is DataStatus.MISSING) != (value is None):
            raise ValueError("%s is empty exactly when the status is Missing" % value_name)
        if self.status is DataStatus.VERIFIED and self.verified_at is None:
            raise ValueError("A Verified record needs verified_at")
        if self.verified_at and self.valid_until and self.valid_until < self.verified_at:
            raise ValueError("valid_until must not be before verified_at")
        if self.status is DataStatus.CONFLICT and not (self.conflict_note or "").strip():
            raise ValueError("A Conflict record needs a conflict_note")

    def effective_status(self, today: date) -> DataStatus:
        """The status on `today`: the stored one, unless the Verified claim no longer holds."""
        if self.status is not DataStatus.VERIFIED:
            return self.status
        if self.source is None or self.source.tier != 1:
            return DataStatus.UNVERIFIED
        if self.valid_until is not None and self.valid_until < today:
            return DataStatus.STALE
        return DataStatus.VERIFIED

    def is_usable(self, today: date) -> bool:
        """True only for a Verified record inside its validity window (valid_until is inclusive)."""
        return self.effective_status(today) is DataStatus.VERIFIED

    def expire(self, today: date):
        """A Verified record past its validity date becomes Stale; others are returned as they are."""
        if (
            self.status is DataStatus.VERIFIED
            and self.valid_until is not None
            and self.valid_until < today
        ):
            return replace(self, status=DataStatus.STALE)
        return self


@dataclass(frozen=True)
class Requirement(_StatusRules):
    """One admission requirement of a programme for one pathway; `value` is None while Missing."""

    kind: str
    label: str
    operator: str
    value: Any
    pathway: str
    status: DataStatus
    source: Optional[Source] = None
    verified_at: Optional[date] = None
    valid_until: Optional[date] = None
    conflict_note: Optional[str] = None
    test: Optional[str] = None
    section_min: Optional[float] = None
    unit: Optional[str] = None

    def __post_init__(self) -> None:
        self._check(REQUIREMENT_KINDS, REQUIREMENT_OPERATORS, "value", self.value)
        if self.kind == "language_min" and self.test is None:
            raise ValueError("A language requirement names its test")


@dataclass(frozen=True)
class Deadline(_StatusRules):
    """A dated step of a programme's admission; `due_date` is None while Missing."""

    kind: str
    label: str
    operator: str
    due_date: Optional[date]
    pathway: str
    status: DataStatus
    source: Optional[Source] = None
    verified_at: Optional[date] = None
    valid_until: Optional[date] = None
    conflict_note: Optional[str] = None

    def __post_init__(self) -> None:
        self._check(DEADLINE_KINDS, DEADLINE_OPERATORS, "due_date", self.due_date)
