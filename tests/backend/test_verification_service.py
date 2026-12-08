"""Verification service (DIP-30): transitions on stored requirements and the verification log."""

from datetime import date, timedelta
from itertools import product

import pytest
from psycopg.types.json import Jsonb

from app.domain.records import DataStatus
from app.domain.verification import DEFAULT_VALIDITY_DAYS, TransitionError
from app.services.verification import (
    NotAdministrator,
    RequirementNotFound,
    VerificationService,
)
from helpers import add_snapshot
from test_verification_rules import ALLOWED

TODAY = date(2026, 12, 10)
NOTE = "Faculty page says 6.0, admissions guide says 6.5."

# A valid stored row for each status (value, verified_at, valid_until, conflict_note).
STORED = {
    "verified": (3.0, date(2026, 9, 1), date(2027, 3, 1), None),
    "unverified": (3.0, None, None, None),
    "stale": (3.0, date(2025, 9, 1), date(2026, 3, 1), None),
    "missing": (None, None, None, None),
    "conflict": (3.0, None, None, NOTE),
}


def _one(conn, query, params=()):
    return conn.execute(query, params).fetchone()


def add_source(conn, tier):
    """A source with one archived snapshot (DIP-32), so its records can be verified."""
    source = _one(
        conn,
        "INSERT INTO sources (url, title, tier) VALUES (%s, 'A source', %s) RETURNING id",
        ("https://example.edu/tier-%d" % tier, tier),
    )["id"]
    add_snapshot(conn, source)
    return source


def add_requirement(conn, ids, status, source=None):
    value, verified_at, valid_until, conflict_note = STORED[status]
    return _one(
        conn,
        "INSERT INTO requirements (programme_id, source_id, kind, label, operator, value, "
        "pathway, status, verified_at, valid_until, conflict_note, snapshot_id) VALUES "
        "(%s, %s, 'gpa_min', 'Minimum GPA', 'gte', %s, 'Standard entry', %s, %s, %s, %s, "
        "CASE WHEN %s THEN (SELECT max(id) FROM source_snapshots WHERE source_id = %s) END) "
        "RETURNING id",
        (
            ids["programme"],
            source or ids["tier1"],
            None if value is None else Jsonb(value),
            status,
            verified_at,
            valid_until,
            conflict_note,
            status in ("verified", "stale"),
            source or ids["tier1"],
        ),
    )["id"]


def stored(conn, requirement):
    return _one(
        conn,
        "SELECT status, value, verified_at, valid_until, conflict_note "
        "FROM requirements WHERE id = %s",
        (requirement,),
    )


def log_rows(conn, requirement):
    return conn.execute(
        "SELECT admin_id, from_status, to_status, note, at FROM verification_log "
        "WHERE requirement_id = %s ORDER BY id",
        (requirement,),
    ).fetchall()


def args_for(current, target):
    """What the administrator supplies for this change."""
    args = {}
    if target == "conflict":
        args["note"] = NOTE
    if current == "missing" and target == "unverified":
        args["value"] = 3.5
    return args


@pytest.fixture
def ids(conn):
    university = _one(
        conn,
        "INSERT INTO universities (name, country) VALUES ('Example University', 'Kazakhstan') "
        "RETURNING id",
    )["id"]
    programme = _one(
        conn,
        "INSERT INTO programmes "
        "(university_id, slug, name, level, field, language, format, official_url) "
        "VALUES (%s, 'example-msc-data-science', 'MSc Data Science', 'master', 'Data science', "
        "'English', 'on_campus', 'https://example.edu/msc-ds') RETURNING id",
        (university,),
    )["id"]
    admin = _one(
        conn,
        "INSERT INTO users (email, role) VALUES ('admin@example.com', 'administrator') "
        "RETURNING id",
    )["id"]
    applicant = _one(
        conn,
        "INSERT INTO users (email, role) VALUES ('applicant@example.com', 'applicant') "
        "RETURNING id",
    )["id"]
    return {
        "programme": programme,
        "tier1": add_source(conn, 1),
        "tier2": add_source(conn, 2),
        "tier3": add_source(conn, 3),
        "admin": admin,
        "applicant": applicant,
    }


@pytest.fixture
def service(conn):
    return VerificationService(conn)


STATUSES = [s.value for s in DataStatus]
PAIRS = list(product(STATUSES, STATUSES))


@pytest.mark.parametrize("current, target", [p for p in PAIRS if p in ALLOWED])
def test_an_allowed_change_is_stored_and_logged(conn, ids, service, current, target):
    requirement = add_requirement(conn, ids, current)

    change = service.change_status(
        requirement, target, ids["admin"], today=TODAY, **args_for(current, target)
    )

    assert stored(conn, requirement)["status"] == target
    [entry] = log_rows(conn, requirement)
    assert (entry["admin_id"], entry["from_status"], entry["to_status"]) == (
        ids["admin"],
        current,
        target,
    )
    assert entry["at"] is not None
    assert (change.from_status, change.to_status, change.at) == (
        DataStatus(current),
        DataStatus(target),
        entry["at"],
    )


@pytest.mark.parametrize("current, target", [p for p in PAIRS if p not in ALLOWED])
def test_a_forbidden_change_is_rejected_and_not_logged(conn, ids, service, current, target):
    requirement = add_requirement(conn, ids, current)
    before = stored(conn, requirement)

    with pytest.raises(TransitionError, match="not an allowed transition"):
        service.change_status(
            requirement, target, ids["admin"], today=TODAY, **args_for(current, target)
        )

    assert stored(conn, requirement) == before
    assert log_rows(conn, requirement) == []


@pytest.mark.parametrize("tier", ["tier2", "tier3"])
@pytest.mark.parametrize("current", ["unverified", "stale", "conflict"])
def test_a_lower_tier_source_cannot_produce_verified(conn, ids, service, current, tier):
    requirement = add_requirement(conn, ids, current, source=ids[tier])
    before = stored(conn, requirement)
    with pytest.raises(TransitionError, match="Tier 1"):
        service.change_status(requirement, "verified", ids["admin"], today=TODAY)
    assert stored(conn, requirement) == before
    assert log_rows(conn, requirement) == []


def test_a_lower_tier_source_can_still_be_marked_conflict(conn, ids, service):
    requirement = add_requirement(conn, ids, "unverified", source=ids["tier2"])
    service.change_status(requirement, "conflict", ids["admin"], note=NOTE, today=TODAY)
    assert stored(conn, requirement)["status"] == "conflict"


def test_verifying_sets_the_dates(conn, ids, service):
    requirement = add_requirement(conn, ids, "unverified")
    service.change_status(requirement, "verified", ids["admin"], note="Checked.", today=TODAY)
    row = stored(conn, requirement)
    assert row["verified_at"] == TODAY
    assert row["valid_until"] == TODAY + timedelta(days=DEFAULT_VALIDITY_DAYS)
    assert log_rows(conn, requirement)[0]["note"] == "Checked."


def test_re_verifying_moves_the_dates_on(conn, ids, service):
    requirement = add_requirement(conn, ids, "verified")
    service.change_status(
        requirement, "verified", ids["admin"], valid_until=date(2027, 8, 31), today=TODAY
    )
    row = stored(conn, requirement)
    assert (row["verified_at"], row["valid_until"]) == (TODAY, date(2027, 8, 31))


def test_a_past_validity_date_is_rejected(conn, ids, service):
    requirement = add_requirement(conn, ids, "unverified")
    with pytest.raises(TransitionError, match="past"):
        service.change_status(
            requirement, "verified", ids["admin"], valid_until=date(2026, 1, 1), today=TODAY
        )
    assert log_rows(conn, requirement) == []


def test_leaving_missing_needs_a_value(conn, ids, service):
    requirement = add_requirement(conn, ids, "missing")
    with pytest.raises(TransitionError, match="needs a value"):
        service.change_status(requirement, "unverified", ids["admin"], today=TODAY)
    service.change_status(requirement, "unverified", ids["admin"], value=3.5, today=TODAY)
    assert stored(conn, requirement)["value"] == 3.5


def test_a_value_is_entered_only_as_unverified(conn, ids, service):
    requirement = add_requirement(conn, ids, "unverified")
    with pytest.raises(TransitionError, match="Unverified"):
        service.change_status(requirement, "verified", ids["admin"], value=3.5, today=TODAY)


def test_marking_missing_clears_the_value_and_dates(conn, ids, service):
    requirement = add_requirement(conn, ids, "stale")
    service.change_status(requirement, "missing", ids["admin"], today=TODAY)
    row = stored(conn, requirement)
    assert (row["value"], row["verified_at"], row["valid_until"]) == (None, None, None)


def test_a_conflict_stores_its_note_and_resolving_clears_it(conn, ids, service):
    requirement = add_requirement(conn, ids, "verified")
    with pytest.raises(TransitionError, match="note"):
        service.change_status(requirement, "conflict", ids["admin"], note="  ", today=TODAY)
    service.change_status(requirement, "conflict", ids["admin"], note=NOTE, today=TODAY)
    assert stored(conn, requirement)["conflict_note"] == NOTE
    service.change_status(requirement, "verified", ids["admin"], today=TODAY)
    assert stored(conn, requirement)["conflict_note"] is None
    assert [r["to_status"] for r in log_rows(conn, requirement)] == ["conflict", "verified"]


def test_each_change_is_logged_from_the_status_before_it(conn, ids, service):
    requirement = add_requirement(conn, ids, "missing")
    path = [
        ("unverified", {"value": 3.0}),
        ("verified", {}),
        ("stale", {}),
        ("verified", {}),
        ("unverified", {}),
        ("missing", {}),
    ]
    for target, extra in path:
        service.change_status(requirement, target, ids["admin"], today=TODAY, **extra)
    rows = log_rows(conn, requirement)
    assert [(r["from_status"], r["to_status"]) for r in rows] == [
        ("missing", "unverified"),
        ("unverified", "verified"),
        ("verified", "stale"),
        ("stale", "verified"),
        ("verified", "unverified"),
        ("unverified", "missing"),
    ]
    assert [r["at"] for r in rows] == sorted(r["at"] for r in rows)


@pytest.mark.parametrize("who", ["applicant", "nobody"])
def test_only_an_administrator_can_change_a_status(conn, ids, service, who):
    requirement = add_requirement(conn, ids, "unverified")
    user = ids["applicant"] if who == "applicant" else -1
    with pytest.raises(NotAdministrator):
        service.change_status(requirement, "verified", user, today=TODAY)
    assert stored(conn, requirement)["status"] == "unverified"
    assert log_rows(conn, requirement) == []


def test_an_unknown_requirement_is_reported(ids, service):
    with pytest.raises(RequirementNotFound):
        service.change_status(-1, "verified", ids["admin"], today=TODAY)


def test_an_unknown_status_is_rejected(conn, ids, service):
    requirement = add_requirement(conn, ids, "unverified")
    with pytest.raises(ValueError):
        service.change_status(requirement, "approved", ids["admin"], today=TODAY)
