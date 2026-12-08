"""Status transition rules (DIP-30): every pair of statuses, allowed or forbidden."""

from itertools import product

import pytest

from app.domain.records import DataStatus
from app.domain.verification import ALLOWED_TRANSITIONS, TransitionError, check_transition

STATUSES = list(DataStatus)

# Written out by hand from diagrams/record-status.mmd, independently of ALLOWED_TRANSITIONS.
ALLOWED = {
    ("missing", "unverified"),
    ("unverified", "verified"),
    ("unverified", "conflict"),
    ("unverified", "missing"),
    ("verified", "verified"),
    ("verified", "stale"),
    ("verified", "conflict"),
    ("verified", "unverified"),
    ("stale", "verified"),
    ("stale", "unverified"),
    ("stale", "conflict"),
    ("stale", "missing"),
    ("conflict", "verified"),
    ("conflict", "unverified"),
    ("conflict", "missing"),
}
PAIRS = list(product(STATUSES, STATUSES))


def _id(pair):
    return "%s->%s" % (pair[0].value, pair[1].value)


def _valid_args(target):
    """Arguments that satisfy every rule except the transition itself."""
    return {
        "source_tier": 1,
        "has_value": target is not DataStatus.MISSING,
        "note": "Two pages disagree." if target is DataStatus.CONFLICT else None,
    }


def test_the_table_matches_the_diagram():
    table = {(a.value, b.value) for a, targets in ALLOWED_TRANSITIONS.items() for b in targets}
    assert table == ALLOWED
    assert set(ALLOWED_TRANSITIONS) == set(STATUSES)


@pytest.mark.parametrize("pair", [p for p in PAIRS if (p[0].value, p[1].value) in ALLOWED], ids=_id)
def test_allowed_transitions_pass(pair):
    current, target = pair
    check_transition(current, target, **_valid_args(target))


@pytest.mark.parametrize(
    "pair", [p for p in PAIRS if (p[0].value, p[1].value) not in ALLOWED], ids=_id
)
def test_forbidden_transitions_are_rejected(pair):
    current, target = pair
    with pytest.raises(TransitionError, match="not an allowed transition"):
        check_transition(current, target, **_valid_args(target))


@pytest.mark.parametrize("tier", [2, 3, None])
@pytest.mark.parametrize(
    "current", sorted(s for s in STATUSES if DataStatus.VERIFIED in ALLOWED_TRANSITIONS[s])
)
def test_only_tier_1_can_produce_verified(current, tier):
    with pytest.raises(TransitionError, match="Tier 1"):
        check_transition(current, DataStatus.VERIFIED, source_tier=tier, has_value=True)


@pytest.mark.parametrize("tier", [2, 3, None])
def test_lower_tiers_can_reach_every_other_status(tier):
    for current, target in PAIRS:
        if (current.value, target.value) in ALLOWED and target is not DataStatus.VERIFIED:
            check_transition(current, target, **dict(_valid_args(target), source_tier=tier))


@pytest.mark.parametrize(
    "pair",
    [p for p in PAIRS if (p[0].value, p[1].value) in ALLOWED and p[1] is not DataStatus.MISSING],
    ids=_id,
)
def test_every_status_but_missing_needs_a_value(pair):
    current, target = pair
    with pytest.raises(TransitionError, match="needs a value"):
        check_transition(current, target, **dict(_valid_args(target), has_value=False))


@pytest.mark.parametrize("note", [None, "", "   "])
@pytest.mark.parametrize("current", ["unverified", "verified", "stale"])
def test_a_conflict_needs_a_note(current, note):
    with pytest.raises(TransitionError, match="note"):
        check_transition(current, "conflict", source_tier=1, has_value=True, note=note)
