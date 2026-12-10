"""The summary of an eligibility report: counts per outcome and gaps grouped by reason.

Pure Python. Outcomes are never merged: Unknown stays Unknown, Pending stays Pending, and the
four counts always add up to the number of requirements.
"""

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional

from app.domain.matching.engine import MET, NOT_MET, PENDING, UNKNOWN
from app.domain.records import DataStatus

OUTCOMES = (MET, NOT_MET, PENDING, UNKNOWN)

# Reason code -> title and what the applicant or the team can do. The order is the order gaps
# are listed in: what the applicant has to close first, then what waits for the profile, then
# what waits for an administrator.
REASONS: Dict[str, Dict[str, str]] = {
    "requirement_not_met": {
        "title": "Requirement not met",
        "action": "Close the gap, or choose another programme or pathway.",
    },
    "planned_not_taken": {
        "title": "Test or exam planned, not taken yet",
        "action": "Take it and enter the result in your profile.",
    },
    "profile_value_missing": {
        "title": "Not in your profile yet",
        "action": "Add the value to your profile.",
    },
    "cannot_compare": {
        "title": "Cannot be compared with the values you gave",
        "action": "Enter the missing detail or a result of the test the programme names.",
    },
    "record_conflict": {
        "title": "Sources disagree",
        "action": "Waiting for an administrator to resolve the conflict.",
    },
    "record_stale": {
        "title": "Source validity expired",
        "action": "Waiting for an administrator to verify the requirement again.",
    },
    "record_unverified": {
        "title": "Requirement not verified yet",
        "action": "Waiting for an administrator to verify it against an official source.",
    },
    "record_missing": {
        "title": "No value stored for the requirement",
        "action": "Waiting for an administrator to enter and verify it.",
    },
}


def reason_of(outcome: str, status: DataStatus, profile_has_value: bool) -> Optional[str]:
    """Why a requirement is a gap, or None when it is Met."""
    if outcome == MET:
        return None
    if status is not DataStatus.VERIFIED:
        return "record_" + status.value
    if outcome == NOT_MET:
        return "requirement_not_met"
    if outcome == PENDING:
        return "planned_not_taken"
    return "cannot_compare" if profile_has_value else "profile_value_missing"


@dataclass(frozen=True)
class GapItem:
    requirement_id: int
    label: str


@dataclass(frozen=True)
class Gap:
    reason: str
    title: str
    action: str
    outcome_counts: Dict[str, int] = field(default_factory=dict)
    requirements: List[GapItem] = field(default_factory=list)


@dataclass(frozen=True)
class Summary:
    total: int
    counts: Dict[str, int]
    gaps: List[Gap]
    all_met: bool


def summarise(rows: Iterable[tuple]) -> Summary:
    """`rows`: (requirement_id, label, outcome, reason) in display order; reason is None if Met."""
    counts = {outcome: 0 for outcome in OUTCOMES}
    grouped: Dict[str, List[tuple]] = {reason: [] for reason in REASONS}
    total = 0
    for requirement_id, label, outcome, reason in rows:
        if outcome not in counts:
            raise ValueError("Unknown outcome: %r" % (outcome,))
        counts[outcome] += 1
        total += 1
        if outcome == MET:
            if reason is not None:
                raise ValueError("A Met requirement has no gap reason")
            continue
        if reason not in grouped:
            raise ValueError("Unknown gap reason: %r" % (reason,))
        grouped[reason].append((requirement_id, label, outcome))
    gaps = []
    for reason, items in grouped.items():
        if not items:
            continue
        by_outcome = {o: sum(1 for i in items if i[2] == o) for o in OUTCOMES}
        gaps.append(
            Gap(
                reason=reason,
                title=REASONS[reason]["title"],
                action=REASONS[reason]["action"],
                outcome_counts={o: n for o, n in by_outcome.items() if n},
                requirements=[GapItem(i, label) for i, label, _ in items],
            )
        )
    return Summary(total, counts, gaps, all_met=total > 0 and counts[MET] == total)
