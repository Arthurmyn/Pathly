"""Pure rules of applications (DIP-42): status transitions and how the checklist is built."""

from datetime import date, datetime, timedelta, timezone

import pytest

from app.domain.applications import (
    STANDARD_DOCUMENT_DETAIL,
    STATUSES,
    TRANSITIONS,
    SourcedRequirement,
    TransitionError,
    build_checklist,
    check_transition,
    next_statuses,
    requirement_key,
    standard_document_keys,
)
from app.domain.records import DataStatus, Requirement, Source
from app.domain.roadmap import STANDARD_DOCUMENTS

TODAY = date(2026, 12, 10)

ALLOWED = {
    ("shortlisted", "preparing"),
    ("shortlisted", "withdrawn"),
    ("preparing", "shortlisted"),
    ("preparing", "submitted"),
    ("preparing", "withdrawn"),
    ("submitted", "accepted"),
    ("submitted", "rejected"),
    ("submitted", "withdrawn"),
    ("accepted", "enrolled"),
    ("accepted", "withdrawn"),
    ("rejected", "shortlisted"),
    ("withdrawn", "shortlisted"),
}
EVERY_PAIR = [(a, b) for a in STATUSES for b in STATUSES]


def test_the_statuses_match_the_database_check():
    assert set(STATUSES) == set(TRANSITIONS)
    assert all(targets <= set(STATUSES) for targets in TRANSITIONS.values())


@pytest.mark.parametrize("current, new", sorted(ALLOWED))
def test_allowed_transitions_pass(current, new):
    check_transition(current, new)


@pytest.mark.parametrize("current, new", [p for p in EVERY_PAIR if p not in ALLOWED])
def test_every_other_transition_is_refused_with_the_allowed_ones_named(current, new):
    with pytest.raises(TransitionError) as caught:
        check_transition(current, new)
    message = str(caught.value)
    assert current in message and new in message
    for target in TRANSITIONS[current]:
        assert target in message


def test_enrolled_is_final():
    assert next_statuses("enrolled") == []
    with pytest.raises(TransitionError, match="final"):
        check_transition("enrolled", "withdrawn")


@pytest.mark.parametrize("current, new", [("bogus", "preparing"), ("shortlisted", "bogus")])
def test_unknown_statuses_are_refused(current, new):
    with pytest.raises(TransitionError, match="Unknown status"):
        check_transition(current, new)


def test_next_statuses_follow_the_order_of_statuses():
    assert next_statuses("submitted") == ["accepted", "rejected", "withdrawn"]
    assert next_statuses("preparing") == ["shortlisted", "submitted", "withdrawn"]
    assert next_statuses("bogus") == []


# --- checklist ----------------------------------------------------------------------------------


TIER1 = Source("https://example.edu/admissions", "Admissions page", 1)


def requirement(kind, label, value, status=DataStatus.VERIFIED, **changes):
    fields = dict(
        kind=kind,
        label=label,
        operator={"documents_ready": "eq", "degree_required": "in"}.get(kind, "gte"),
        value=value,
        pathway="Standard entry",
        status=status,
        source=TIER1,
        verified_at=TODAY - timedelta(days=10) if status is DataStatus.VERIFIED else None,
        valid_until=TODAY + timedelta(days=30) if status is DataStatus.VERIFIED else None,
    )
    fields.update(changes)
    return Requirement(**fields)


def sourced(requirement_id, record, url="https://example.edu/admissions"):
    return SourcedRequirement(requirement_id, record, url)


def test_items_come_in_order_requirements_then_programme_documents_then_standard_documents():
    items = build_checklist(
        [
            sourced(3, requirement("documents_ready", "Portfolio", True)),
            sourced(1, requirement("gpa_min", "Minimum GPA", 3.5)),
        ],
        {},
        TODAY,
    )
    assert [i.key for i in items] == ["req-1", "req-3"] + [k for k, _, _ in STANDARD_DOCUMENTS]
    gpa, portfolio = items[0], items[1]
    assert (gpa.kind, gpa.requirement_kind, gpa.requirement_id) == (
        "requirement",
        "gpa_min",
        1,
    )
    assert (portfolio.kind, portfolio.requirement_kind) == (
        "document",
        "documents_ready",
    )
    assert gpa.source_url == "https://example.edu/admissions"
    assert gpa.detail and gpa.verification
    assert not any(i.done for i in items)


def test_a_record_that_is_not_verified_today_is_marked_to_verify():
    items = build_checklist(
        [
            sourced(1, requirement("gpa_min", "Fresh", 3.0)),
            sourced(2, requirement("gpa_min", "Unverified", 3.0, DataStatus.UNVERIFIED)),
            sourced(
                3,
                requirement("gpa_min", "Expired", 3.0, valid_until=TODAY - timedelta(days=1)),
            ),
            sourced(4, requirement("gpa_min", "Missing", None, DataStatus.MISSING)),
        ],
        {},
        TODAY,
    )
    by_label = {i.label: i for i in items}
    assert (by_label["Fresh"].data_status, by_label["Fresh"].to_verify) == (
        "verified",
        False,
    )
    assert (by_label["Unverified"].data_status, by_label["Unverified"].to_verify) == (
        "unverified",
        True,
    )
    assert (by_label["Expired"].data_status, by_label["Expired"].to_verify) == (
        "stale",
        True,
    )
    assert (by_label["Missing"].data_status, by_label["Missing"].to_verify) == (
        "missing",
        True,
    )


def test_ticks_mark_items_done_and_unknown_ticks_are_ignored():
    at = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
    items = build_checklist(
        [sourced(1, requirement("gpa_min", "Minimum GPA", 3.5))],
        {"req-1": at, "doc-cv": at, "req-999": at},
        TODAY,
    )
    done = {i.key: i.done_at for i in items if i.done}
    assert done == {"req-1": at, "doc-cv": at}


def test_standard_documents_need_no_verification():
    items = build_checklist([], {}, TODAY)
    assert {i.key for i in items} == standard_document_keys()
    for item in items:
        assert item.kind == "document" and item.detail == STANDARD_DOCUMENT_DETAIL
        assert (item.data_status, item.to_verify, item.requirement_id) == (
            None,
            False,
            None,
        )


def test_requirement_keys():
    assert requirement_key(42) == "req-42"
