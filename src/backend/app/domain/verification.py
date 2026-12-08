"""Status transitions of a stored record (FR-07): which changes an administrator may make.

Plain Python, no database. The diagram is diagrams/record-status.mmd:

    Missing    -> Unverified                         a value is entered from a source
    Unverified -> Verified | Conflict | Missing
    Verified   -> Verified | Stale | Conflict | Unverified
    Stale      -> Verified | Unverified | Conflict | Missing
    Conflict   -> Verified | Unverified | Missing

Verified -> Verified is a re-verification: the record is checked again and its dates move on.
Any other change to the same status does nothing and is refused. Further rules, the same as the
constraints of the `requirements` table:
- only a Tier 1 source (an official page or document) can make a record Verified;
- every status except Missing needs a value; Missing clears it;
- a Conflict needs a note that says which sources disagree.
Stale is a Verified record that can no longer be relied on, so only Verified leads to it.
"""

from typing import Dict, FrozenSet, Optional

from app.domain.records import DataStatus

V = DataStatus.VERIFIED
U = DataStatus.UNVERIFIED
S = DataStatus.STALE
M = DataStatus.MISSING
C = DataStatus.CONFLICT

ALLOWED_TRANSITIONS: Dict[DataStatus, FrozenSet[DataStatus]] = {
    M: frozenset({U}),
    U: frozenset({V, C, M}),
    V: frozenset({V, S, C, U}),
    S: frozenset({V, U, C, M}),
    C: frozenset({V, U, M}),
}


# How long a verification holds unless the administrator gives a validity date (as in the demo).
DEFAULT_VALIDITY_DAYS = 180


class TransitionError(ValueError):
    """The requested status change is not allowed; the message says why."""


def check_transition(
    current: DataStatus,
    target: DataStatus,
    source_tier: Optional[int],
    has_value: bool,
    note: Optional[str] = None,
) -> None:
    """Raise TransitionError unless `current -> target` is allowed for this record.

    `source_tier` is the tier of the record's source (None if it has none), `has_value` tells
    whether the record holds a value after the change and `note` is the administrator's note.
    """
    current, target = DataStatus(current), DataStatus(target)
    if target not in ALLOWED_TRANSITIONS[current]:
        raise TransitionError(
            "%s -> %s is not an allowed transition" % (current.value, target.value)
        )
    if target is V and source_tier != 1:
        raise TransitionError("Only a Tier 1 source can make a record Verified")
    if target is not M and not has_value:
        raise TransitionError("A %s record needs a value" % target.value.capitalize())
    if target is C and not (note or "").strip():
        raise TransitionError("A Conflict needs a note that says which sources disagree")
