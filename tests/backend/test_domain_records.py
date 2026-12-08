"""Requirement and Deadline status rules (DIP-29): every status and the validity boundary."""
from dataclasses import FrozenInstanceError
from datetime import date, timedelta

import pytest

from app.domain.records import DataStatus, Deadline, Requirement, Source

TIER1 = Source("https://example.edu/admissions", "Official admissions page", 1)
TIER2 = Source("https://news.example/post", "News article", 2)
VERIFIED_AT = date(2026, 9, 1)
LAST_DAY = date(2027, 3, 11)  # valid_until used in the boundary tests


def requirement(status="verified", **changes):
    row = {
        "kind": "gpa_min",
        "label": "GPA at least 3.0",
        "operator": "gte",
        "value": None if status == "missing" else 3.0,
        "pathway": "Standard",
        "status": status,
        "source": TIER1,
        "verified_at": VERIFIED_AT,
        "valid_until": LAST_DAY,
        "conflict_note": "Two pages disagree" if status == "conflict" else None,
    }
    row.update(changes)
    return Requirement(**row)


def deadline(status="verified", **changes):
    row = {
        "kind": "application",
        "label": "Application deadline",
        "operator": "lte",
        "due_date": None if status == "missing" else date(2027, 1, 15),
        "pathway": "Standard",
        "status": status,
        "source": TIER1,
        "verified_at": VERIFIED_AT,
        "valid_until": LAST_DAY,
        "conflict_note": "Two pages disagree" if status == "conflict" else None,
    }
    row.update(changes)
    return Deadline(**row)


# Both classes follow the same rules, so every test runs for both.
make = pytest.mark.parametrize("build", [requirement, deadline], ids=["Requirement", "Deadline"])
STATUSES = ["verified", "unverified", "stale", "missing", "conflict"]


# --- is_usable: every status ----------------------------------------------------------------------


@make
def test_a_verified_record_inside_its_window_is_usable(build):
    record = build("verified")
    assert record.is_usable(date(2026, 10, 19))
    assert record.effective_status(date(2026, 10, 19)) is DataStatus.VERIFIED


@make
@pytest.mark.parametrize("status", ["unverified", "stale", "missing", "conflict"])
def test_no_other_status_is_usable_even_inside_the_window(build, status):
    record = build(status)
    assert not record.is_usable(date(2026, 10, 19))
    assert record.effective_status(date(2026, 10, 19)) is DataStatus(status)


@make
@pytest.mark.parametrize("source", [None, TIER2, Source("https://x.example", "Forum", 3)])
def test_a_verified_record_without_a_tier_1_source_is_not_usable(build, source):
    record = build("verified", source=source)
    assert not record.is_usable(date(2026, 10, 19))
    assert record.effective_status(date(2026, 10, 19)) is DataStatus.UNVERIFIED


# --- the validity boundary: one day before, on, one day after -------------------------------------


@make
@pytest.mark.parametrize(
    "offset, usable, status",
    [
        (-1, True, DataStatus.VERIFIED),  # the day before valid_until
        (0, True, DataStatus.VERIFIED),  # valid_until itself is the last valid day
        (1, False, DataStatus.STALE),  # the day after
    ],
)
def test_validity_boundary_for_is_usable(build, offset, usable, status):
    record = build("verified")
    today = LAST_DAY + timedelta(days=offset)
    assert record.is_usable(today) is usable
    assert record.effective_status(today) is status


@make
@pytest.mark.parametrize("offset, becomes_stale", [(-1, False), (0, False), (1, True)])
def test_validity_boundary_for_expire(build, offset, becomes_stale):
    record = build("verified")
    expired = record.expire(LAST_DAY + timedelta(days=offset))
    assert (expired.status is DataStatus.STALE) is becomes_stale
    assert (expired is record) is not becomes_stale  # unchanged records come back as they are


@make
def test_a_record_without_a_validity_date_never_expires(build):
    record = build("verified", valid_until=None)
    assert record.is_usable(date(2099, 1, 1))
    assert record.expire(date(2099, 1, 1)) is record


@make
def test_a_record_is_usable_on_the_day_it_was_verified(build):
    assert build("verified").is_usable(VERIFIED_AT)


# --- expire: every status -------------------------------------------------------------------------


@make
def test_expire_turns_only_a_verified_record_stale(build):
    after = LAST_DAY + timedelta(days=1)
    assert build("verified").expire(after).status is DataStatus.STALE
    for status in ["unverified", "stale", "missing", "conflict"]:
        record = build(status)
        assert record.expire(after) is record  # nothing to change, even past the date


@make
def test_expire_returns_a_copy_and_keeps_the_other_fields(build):
    record = build("verified")
    expired = record.expire(LAST_DAY + timedelta(days=1))
    assert expired is not record and record.status is DataStatus.VERIFIED
    assert (expired.label, expired.source, expired.verified_at, expired.valid_until) == (
        record.label,
        record.source,
        record.verified_at,
        record.valid_until,
    )
    assert expired.expire(LAST_DAY + timedelta(days=30)) is expired  # a second call changes nothing
    assert not expired.is_usable(LAST_DAY + timedelta(days=1))


@make
def test_records_are_immutable(build):
    with pytest.raises(FrozenInstanceError):
        build("verified").status = DataStatus.STALE


@make
def test_the_status_can_be_given_as_its_stored_string(build):
    assert build("verified").status is DataStatus.VERIFIED


# --- the same rules the database enforces ---------------------------------------------------------


@make
@pytest.mark.parametrize(
    "changes",
    [
        {"status": "excellent"},
        {"status": "verified", "verified_at": None},
        {"verified_at": date(2027, 4, 1)},  # valid_until before verified_at
        {"status": "conflict", "conflict_note": " "},
        {"label": " "},
        {"pathway": ""},
        {"operator": "ne"},
        {"kind": "visa"},
    ],
)
def test_invalid_records_are_refused(build, changes):
    with pytest.raises(ValueError):
        build(**changes)


def test_a_value_is_empty_exactly_when_the_status_is_missing():
    with pytest.raises(ValueError):
        requirement("missing", value=3.0)
    with pytest.raises(ValueError):
        requirement("unverified", value=None)
    with pytest.raises(ValueError):
        deadline("missing", due_date=date(2027, 1, 15))
    with pytest.raises(ValueError):
        deadline("unverified", due_date=None)


def test_a_language_requirement_names_its_test():
    with pytest.raises(ValueError):
        requirement(kind="language_min", test=None)
    assert requirement(kind="language_min", test="ielts", section_min=6.0).test == "ielts"


def test_a_source_tier_is_1_2_or_3():
    with pytest.raises(ValueError):
        Source("https://example.edu", "Page", 4)
