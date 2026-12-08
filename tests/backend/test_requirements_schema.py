"""Database constraints on sources, programmes, requirements and deadlines (DIP-24)."""

from datetime import date

import pytest
from psycopg import errors
from psycopg.types.json import Jsonb

from helpers import add_snapshot

REQUIREMENT_COLUMNS = (
    "programme_id",
    "source_id",
    "kind",
    "label",
    "operator",
    "value",
    "test",
    "section_min",
    "pathway",
    "status",
    "verified_at",
    "valid_until",
    "conflict_note",
    "snapshot_id",
)
DEADLINE_COLUMNS = (
    "programme_id",
    "source_id",
    "kind",
    "label",
    "operator",
    "due_date",
    "pathway",
    "status",
    "verified_at",
    "valid_until",
    "conflict_note",
)


@pytest.fixture
def ids(conn):
    """One university, programme and Tier 1 source to attach records to."""
    university = conn.execute(
        "INSERT INTO universities (name, country) "
        "VALUES ('Example University', 'Kazakhstan') RETURNING id"
    ).fetchone()["id"]
    programme = conn.execute(
        "INSERT INTO programmes "
        "(university_id, slug, name, level, field, language, format, official_url) "
        "VALUES (%s, 'example-msc-data-science', 'MSc Data Science', 'master', 'Data science', "
        "'English', 'on_campus', 'https://example.edu/msc-ds') RETURNING id",
        (university,),
    ).fetchone()["id"]
    source = conn.execute(
        "INSERT INTO sources (url, title, tier) "
        "VALUES ('https://example.edu/msc-ds/requirements', 'Official requirements', 1) "
        "RETURNING id"
    ).fetchone()["id"]
    snapshot = add_snapshot(conn, source)
    return {
        "university": university,
        "programme": programme,
        "source": source,
        "snapshot": snapshot,
    }


def _insert(conn, table, columns, row):
    sql = "INSERT INTO %s (%s) VALUES (%s) RETURNING id" % (
        table,
        ", ".join(columns),
        ", ".join(["%s"] * len(columns)),
    )
    return conn.execute(sql, [row[c] for c in columns]).fetchone()["id"]


def requirement(ids, **changes):
    row = {
        "programme_id": ids["programme"],
        "source_id": ids["source"],
        "kind": "gpa_min",
        "label": "Minimum GPA",
        "operator": "gte",
        "value": Jsonb(3.0),
        "test": None,
        "section_min": None,
        "pathway": "Standard entry",
        "status": "verified",
        "verified_at": date(2026, 9, 12),
        "valid_until": date(2027, 3, 11),
        "conflict_note": None,
        "snapshot_id": ids["snapshot"],
    }
    row.update(changes)
    return row


def deadline(ids, **changes):
    row = {
        "programme_id": ids["programme"],
        "source_id": ids["source"],
        "kind": "application",
        "label": "Application deadline",
        "operator": "lte",
        "due_date": date(2027, 1, 15),
        "pathway": "Standard entry",
        "status": "verified",
        "verified_at": date(2026, 9, 14),
        "valid_until": date(2027, 8, 31),
        "conflict_note": None,
    }
    row.update(changes)
    return row


def insert_requirement(conn, row):
    return _insert(conn, "requirements", REQUIREMENT_COLUMNS, row)


def insert_deadline(conn, row):
    return _insert(conn, "deadlines", DEADLINE_COLUMNS, row)


def rejects(conn, error, action):
    """The statement fails with `error`; a savepoint keeps the test's transaction usable."""
    with pytest.raises(error), conn.transaction():
        action()


# --- requirements -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"status": "unverified", "verified_at": None, "valid_until": None},
        {"status": "stale"},
        {"status": "missing", "value": None},
        {
            "status": "conflict",
            "conflict_note": "Faculty page says 6.0, admissions guide says 6.5.",
        },
        {"kind": "degree_required", "operator": "in", "value": Jsonb(["bachelor"])},
        {"kind": "exam_required", "operator": "eq", "value": Jsonb("Mathematics entrance exam")},
        {"kind": "language_min", "value": Jsonb(6.5), "test": "ielts", "section_min": 6.0},
        {"kind": "language_min", "value": Jsonb(90), "test": "toefl"},
    ],
    ids=[
        "verified",
        "unverified",
        "stale",
        "missing",
        "conflict",
        "in-list",
        "eq-string",
        "ielts",
        "toefl",
    ],
)
def test_valid_requirements_are_accepted(conn, ids, changes):
    assert insert_requirement(conn, requirement(ids, **changes))


@pytest.mark.parametrize(
    "changes, error",
    [
        # Every requirement has a source and a status.
        ({"source_id": None}, errors.NotNullViolation),
        ({"status": None}, errors.NotNullViolation),
        ({"status": "approved"}, errors.CheckViolation),
        ({"source_id": 999_999_999}, errors.ForeignKeyViolation),
        ({"programme_id": 999_999_999}, errors.ForeignKeyViolation),
        ({"programme_id": None}, errors.NotNullViolation),
        # Type, operator and value.
        ({"kind": "age_max"}, errors.CheckViolation),
        ({"operator": "like"}, errors.CheckViolation),
        ({"operator": "gte", "value": Jsonb("3.0")}, errors.CheckViolation),
        ({"operator": "in", "value": Jsonb([])}, errors.CheckViolation),
        ({"operator": "in", "value": Jsonb(3.0)}, errors.CheckViolation),
        ({"operator": "eq", "value": Jsonb({"min": 3})}, errors.CheckViolation),
        ({"label": "  "}, errors.CheckViolation),
        ({"pathway": ""}, errors.CheckViolation),
        ({"pathway": None}, errors.NotNullViolation),
        # Status rules.
        ({"status": "missing"}, errors.CheckViolation),  # a value is stored, so it is not Missing
        ({"status": "unverified", "value": None}, errors.CheckViolation),
        ({"verified_at": None}, errors.CheckViolation),
        ({"valid_until": date(2026, 1, 1)}, errors.CheckViolation),
        ({"status": "conflict"}, errors.CheckViolation),
        ({"status": "conflict", "conflict_note": "   "}, errors.CheckViolation),
        # Language tests.
        ({"kind": "language_min", "test": None}, errors.CheckViolation),
        ({"kind": "language_min", "test": "duolingo"}, errors.CheckViolation),
        ({"kind": "language_min", "test": "toefl", "section_min": 6.0}, errors.CheckViolation),
    ],
)
def test_invalid_requirements_are_rejected(conn, ids, changes, error):
    rejects(conn, error, lambda: insert_requirement(conn, requirement(ids, **changes)))


def test_an_existing_requirement_cannot_lose_its_source_or_status(conn, ids):
    rid = insert_requirement(conn, requirement(ids))
    rejects(
        conn,
        errors.NotNullViolation,
        lambda: conn.execute("UPDATE requirements SET source_id = NULL WHERE id = %s", (rid,)),
    )
    rejects(
        conn,
        errors.NotNullViolation,
        lambda: conn.execute("UPDATE requirements SET status = NULL WHERE id = %s", (rid,)),
    )


# --- deadlines ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"status": "missing", "due_date": None, "verified_at": None, "valid_until": None},
        {"status": "unverified", "verified_at": None, "valid_until": None},
        {"kind": "scholarship", "operator": "gte", "label": "Applications open"},
    ],
    ids=["verified", "missing", "unverified", "opens-on"],
)
def test_valid_deadlines_are_accepted(conn, ids, changes):
    assert insert_deadline(conn, deadline(ids, **changes))


@pytest.mark.parametrize(
    "changes, error",
    [
        ({"source_id": None}, errors.NotNullViolation),
        ({"status": None}, errors.NotNullViolation),
        ({"status": "done"}, errors.CheckViolation),
        ({"source_id": 999_999_999}, errors.ForeignKeyViolation),
        ({"kind": "exam"}, errors.CheckViolation),
        ({"operator": "in"}, errors.CheckViolation),
        ({"status": "missing"}, errors.CheckViolation),
        ({"due_date": None}, errors.CheckViolation),
        ({"verified_at": None}, errors.CheckViolation),
        ({"valid_until": date(2026, 1, 1)}, errors.CheckViolation),
        ({"status": "conflict"}, errors.CheckViolation),
    ],
)
def test_invalid_deadlines_are_rejected(conn, ids, changes, error):
    rejects(conn, error, lambda: insert_deadline(conn, deadline(ids, **changes)))


# --- sources and programmes ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "url, title, tier",
    [
        ("https://example.edu/a", "Page", 4),
        ("https://example.edu/a", "Page", 0),
        ("example.edu/a", "Page", 1),
        ("https://example.edu/a b", "Page", 1),
        ("https://example.edu/a", " ", 1),
    ],
)
def test_invalid_sources_are_rejected(conn, url, title, tier):
    rejects(
        conn,
        errors.CheckViolation,
        lambda: conn.execute(
            "INSERT INTO sources (url, title, tier) VALUES (%s, %s, %s)", (url, title, tier)
        ),
    )


def test_a_source_url_is_stored_once(conn, ids):
    rejects(
        conn,
        errors.UniqueViolation,
        lambda: conn.execute(
            "INSERT INTO sources (url, title, tier) "
            "VALUES ('https://example.edu/msc-ds/requirements', 'Copy', 2)"
        ),
    )


@pytest.mark.parametrize(
    "column, value, error",
    [
        ("level", "diploma", errors.CheckViolation),
        ("format", "remote", errors.CheckViolation),
        ("slug", "MSc Data Science", errors.CheckViolation),
        ("slug", "example-msc-data-science", errors.UniqueViolation),  # taken by the fixture
        ("official_url", "not a url", errors.CheckViolation),
        ("university_id", 999_999_999, errors.ForeignKeyViolation),
    ],
)
def test_invalid_programmes_are_rejected(conn, ids, column, value, error):
    row = {
        "university_id": ids["university"],
        "slug": "example-bsc-cs",
        "name": "BSc Computer Science",
        "level": "bachelor",
        "field": "Computer science",
        "language": "English",
        "format": "on_campus",
        "official_url": "https://example.edu/bsc-cs",
    }
    row[column] = value
    rejects(conn, error, lambda: _insert(conn, "programmes", tuple(row), row))


# --- deleting -----------------------------------------------------------------------------------


def _source_without_snapshots(conn):
    """A source that only the record under test uses (snapshots would also block a delete)."""
    return conn.execute(
        "INSERT INTO sources (url, title, tier) "
        "VALUES ('https://example.edu/bare', 'Bare page', 1) RETURNING id"
    ).fetchone()["id"]


def test_a_source_in_use_cannot_be_deleted(conn, ids):
    source = _source_without_snapshots(conn)
    insert_requirement(
        conn,
        requirement(ids, source_id=source, status="unverified", verified_at=None, snapshot_id=None),
    )
    rejects(
        conn,
        errors.ForeignKeyViolation,
        lambda: conn.execute("DELETE FROM sources WHERE id = %s", (source,)),
    )


def test_a_source_used_only_by_a_deadline_cannot_be_deleted(conn, ids):
    source = _source_without_snapshots(conn)
    insert_deadline(conn, deadline(ids, source_id=source))
    rejects(
        conn,
        errors.ForeignKeyViolation,
        lambda: conn.execute("DELETE FROM sources WHERE id = %s", (source,)),
    )


def test_a_university_with_programmes_cannot_be_deleted(conn, ids):
    rejects(
        conn,
        errors.ForeignKeyViolation,
        lambda: conn.execute("DELETE FROM universities WHERE id = %s", (ids["university"],)),
    )


def test_deleting_a_programme_removes_its_requirements_and_deadlines(conn, ids):
    insert_requirement(conn, requirement(ids))
    insert_deadline(conn, deadline(ids))
    conn.execute("DELETE FROM programmes WHERE id = %s", (ids["programme"],))
    assert conn.execute("SELECT count(*) AS n FROM requirements").fetchone()["n"] == 0
    assert conn.execute("SELECT count(*) AS n FROM deadlines").fetchone()["n"] == 0
    # The source stays: other records may still need it.
    assert conn.execute("SELECT count(*) AS n FROM sources").fetchone()["n"] == 1
