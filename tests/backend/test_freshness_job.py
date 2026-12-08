"""Scheduled freshness job (DIP-31): time travel to Stale, and source change flags."""

from datetime import date, timedelta

import psycopg
import pytest
from psycopg import errors
from psycopg.types.json import Jsonb

from app.domain.freshness import snapshot_hash
from app.jobs import freshness
from app.jobs.fetch import FetchError
from app.domain.verification import TransitionError
from app.services.source_archive import SourceArchive
from app.services.verification import VerificationService
from helpers import add_snapshot, migrate_up

TODAY = date(2026, 12, 10)
PAGE = b"<html><body><h1>MSc Data Science</h1><p>IELTS 6.5, GPA 3.0</p></body></html>"
SAME_PAGE = b"<html><body class='v2'><h1>MSc Data Science</h1>\n<p>IELTS  6.5, GPA 3.0</p></body>"
CHANGED_PAGE = b"<html><body><h1>MSc Data Science</h1><p>IELTS 7.0, GPA 3.0</p></body></html>"


def _one(conn, query, params=()):
    return conn.execute(query, params).fetchone()


def add_source(conn, url, snapshot=None):
    """A Tier 1 source; `snapshot` is the archived page content (DIP-32), if any."""
    source = _one(
        conn,
        "INSERT INTO sources (url, title, tier) VALUES (%s, 'Official page', 1) RETURNING id",
        (url,),
    )["id"]
    if snapshot is not None:
        add_snapshot(conn, source, snapshot)
    return source


def add_requirement(conn, ids, status="verified", verified_at=TODAY, valid_until=None, source=None):
    return _one(
        conn,
        "INSERT INTO requirements (programme_id, source_id, kind, label, operator, value, "
        "pathway, status, verified_at, valid_until, conflict_note, snapshot_id) VALUES "
        "(%s, %s, 'gpa_min', 'Minimum GPA', 'gte', %s, 'Standard entry', %s, %s, %s, %s, "
        "CASE WHEN %s THEN (SELECT max(id) FROM source_snapshots WHERE source_id = %s) END) "
        "RETURNING id",
        (
            ids["programme"],
            source or ids["source"],
            None if status == "missing" else Jsonb(3.0),
            status,
            verified_at if status in ("verified", "stale") else None,
            valid_until,
            "Two pages disagree." if status == "conflict" else None,
            status in ("verified", "stale"),
            source or ids["source"],
        ),
    )["id"]


def add_deadline(
    conn, ids, status="verified", due_date=date(2027, 1, 15), valid_until=None, source=None
):
    return _one(
        conn,
        "INSERT INTO deadlines (programme_id, source_id, kind, label, operator, due_date, "
        "pathway, status, verified_at, valid_until, conflict_note) VALUES "
        "(%s, %s, 'application', 'Application deadline', 'lte', %s, 'Standard entry', %s, %s, %s, "
        "%s) "
        "RETURNING id",
        (
            ids["programme"],
            source or ids["source"],
            None if status == "missing" else due_date,
            status,
            TODAY if status == "verified" else None,
            valid_until,
            "Two pages disagree." if status == "conflict" else None,
        ),
    )["id"]


def status(conn, table, record):
    return _one(conn, "SELECT status FROM " + table + " WHERE id = %s", (record,))["status"]


def flag(conn, table, record):
    return _one(conn, "SELECT source_changed_at FROM " + table + " WHERE id = %s", (record,))[
        "source_changed_at"
    ]


def system_log(conn, requirement):
    return conn.execute(
        "SELECT admin_id, actor, from_status, to_status, note FROM verification_log "
        "WHERE requirement_id = %s ORDER BY id",
        (requirement,),
    ).fetchall()


class FakeWeb:
    """Serves page bodies by URL and remembers what was requested; no network."""

    def __init__(self, pages):
        self.pages = pages
        self.requested = []

    def __call__(self, url):
        self.requested.append(url)
        page = self.pages[url]
        if isinstance(page, Exception):
            raise page
        return page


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
    source = add_source(conn, "https://example.edu/msc-ds/admission", PAGE)
    return {"programme": programme, "admin": admin, "source": source}


# --- expiry: time travel -------------------------------------------------------------------------


def test_time_travel_makes_a_verified_requirement_stale(conn, ids):
    requirement = add_requirement(conn, ids, valid_until=date(2027, 6, 8))

    freshness.run(conn, date(2027, 6, 8), fetch=None)  # the last valid day
    assert status(conn, "requirements", requirement) == "verified"

    report = freshness.run(conn, date(2027, 6, 9), fetch=None)
    assert status(conn, "requirements", requirement) == "stale"
    assert report.stale_requirements == [requirement]
    assert system_log(conn, requirement) == [
        {
            "admin_id": None,
            "actor": "system",
            "from_status": "verified",
            "to_status": "stale",
            "note": "Validity ended on 2027-06-08",
        }
    ]


def test_a_requirement_verified_by_an_administrator_is_stale_after_180_days(conn, ids):
    requirement = add_requirement(conn, ids, status="unverified")
    VerificationService(conn).change_status(requirement, "verified", ids["admin"], today=TODAY)

    freshness.run(conn, TODAY + timedelta(days=180), fetch=None)
    assert status(conn, "requirements", requirement) == "verified"
    freshness.run(conn, TODAY + timedelta(days=181), fetch=None)
    assert status(conn, "requirements", requirement) == "stale"
    assert [r["actor"] for r in system_log(conn, requirement)] == ["administrator", "system"]


def test_a_requirement_without_valid_until_expires_180_days_after_verification(conn, ids):
    requirement = add_requirement(conn, ids, verified_at=date(2026, 9, 1), valid_until=None)
    last_day = date(2026, 9, 1) + timedelta(days=180)
    freshness.run(conn, last_day, fetch=None)
    assert status(conn, "requirements", requirement) == "verified"
    freshness.run(conn, last_day + timedelta(days=1), fetch=None)
    assert status(conn, "requirements", requirement) == "stale"


def test_a_deadline_is_stale_after_its_admission_cycle(conn, ids):
    deadline = add_deadline(conn, ids, due_date=date(2027, 1, 15), valid_until=None)

    freshness.run(conn, date(2027, 8, 31), fetch=None)
    assert status(conn, "deadlines", deadline) == "verified"
    report = freshness.run(conn, date(2027, 9, 1), fetch=None)
    assert status(conn, "deadlines", deadline) == "stale"
    assert report.stale_deadlines == [deadline]


def test_a_deadline_with_valid_until_expires_on_that_date(conn, ids):
    deadline = add_deadline(conn, ids, valid_until=date(2027, 2, 1))
    freshness.run(conn, date(2027, 2, 2), fetch=None)
    assert status(conn, "deadlines", deadline) == "stale"


@pytest.mark.parametrize("record_status", ["unverified", "stale", "missing", "conflict"])
def test_records_that_are_not_verified_are_left_alone(conn, ids, record_status):
    requirement = add_requirement(conn, ids, status=record_status)
    deadline = add_deadline(conn, ids, status=record_status)
    report = freshness.run(conn, date(2030, 1, 1), fetch=None)
    assert status(conn, "requirements", requirement) == record_status
    assert status(conn, "deadlines", deadline) == record_status
    assert (report.stale_requirements, report.stale_deadlines) == ([], [])
    assert system_log(conn, requirement) == []


def test_running_twice_on_the_same_day_changes_nothing_more(conn, ids):
    requirement = add_requirement(conn, ids, valid_until=date(2027, 1, 1))
    later = date(2027, 6, 1)
    freshness.run(conn, later, fetch=None)
    second = freshness.run(conn, later, fetch=None)
    assert (second.stale_requirements, second.stale_deadlines) == ([], [])
    assert len(system_log(conn, requirement)) == 1


# --- source change flag --------------------------------------------------------------------------


def test_a_changed_hash_flags_the_records_of_that_source(conn, ids):
    other_source = add_source(conn, "https://example.edu/other", PAGE)
    requirement = add_requirement(conn, ids)
    deadline = add_deadline(conn, ids, status="unverified")
    missing = add_requirement(conn, ids, status="missing")
    elsewhere = add_requirement(conn, ids, source=other_source)
    web = FakeWeb(
        {
            "https://example.edu/msc-ds/admission": CHANGED_PAGE,
            "https://example.edu/other": PAGE,
        }
    )

    report = freshness.run(conn, TODAY, fetch=web)

    assert report.changed_sources == [ids["source"]]
    assert report.flagged_requirements == [requirement]
    assert report.flagged_deadlines == [deadline]
    assert flag(conn, "requirements", requirement) is not None
    assert flag(conn, "deadlines", deadline) is not None
    assert flag(conn, "requirements", missing) is None
    assert flag(conn, "requirements", elsewhere) is None
    source = _one(
        conn, "SELECT last_hash, last_checked_at FROM sources WHERE id = %s", (ids["source"],)
    )
    assert source["last_hash"] == snapshot_hash(CHANGED_PAGE) != snapshot_hash(PAGE)
    assert source["last_checked_at"] is not None


def test_an_unchanged_page_flags_nothing(conn, ids):
    requirement = add_requirement(conn, ids)
    web = FakeWeb({"https://example.edu/msc-ds/admission": SAME_PAGE})
    report = freshness.run(conn, TODAY, fetch=web)
    assert report.changed_sources == []
    assert flag(conn, "requirements", requirement) is None
    last = _one(conn, "SELECT last_hash FROM sources WHERE id = %s", (ids["source"],))
    assert last["last_hash"] == snapshot_hash(PAGE)


def test_a_flag_keeps_the_time_it_was_first_raised(conn, ids):
    requirement = add_requirement(conn, ids)
    web = FakeWeb({"https://example.edu/msc-ds/admission": CHANGED_PAGE})
    freshness.run(conn, TODAY, fetch=web)
    # Move the flag into the past, so a second flag would show as a newer time.
    conn.execute("UPDATE requirements SET source_changed_at = source_changed_at - interval '1 day'")
    first = flag(conn, "requirements", requirement)
    report = freshness.run(conn, TODAY, fetch=web)
    assert flag(conn, "requirements", requirement) == first
    assert report.flagged_requirements == []


def test_an_unreachable_page_flags_nothing(conn, ids):
    requirement = add_requirement(conn, ids)
    web = FakeWeb({"https://example.edu/msc-ds/admission": FetchError("timed out")})
    report = freshness.run(conn, TODAY, fetch=web)
    assert report.unreachable_sources == [ids["source"]]
    assert flag(conn, "requirements", requirement) is None
    last = _one(conn, "SELECT last_hash FROM sources WHERE id = %s", (ids["source"],))
    assert last["last_hash"] is None  # nothing was archived through the service in this test


def test_sources_without_a_snapshot_are_not_downloaded(conn, ids):
    add_source(conn, "https://example.edu/no-snapshot")
    web = FakeWeb({"https://example.edu/msc-ds/admission": PAGE})
    freshness.run(conn, TODAY, fetch=web)
    assert web.requested == ["https://example.edu/msc-ds/admission"]


def test_a_changed_page_is_archived_before_re_verifying(conn, ids):
    requirement = add_requirement(conn, ids)
    web = FakeWeb({"https://example.edu/msc-ds/admission": CHANGED_PAGE})
    freshness.run(conn, TODAY, fetch=web)
    assert flag(conn, "requirements", requirement) is not None
    service = VerificationService(conn)

    # The latest snapshot is older than the change the job saw: archive the page first.
    with pytest.raises(TransitionError, match="archive it again"):
        service.change_status(requirement, "verified", ids["admin"], today=TODAY)
    assert flag(conn, "requirements", requirement) is not None

    snapshot = SourceArchive(conn).store(ids["source"], CHANGED_PAGE, "text/html")
    service.change_status(requirement, "verified", ids["admin"], today=TODAY)

    assert flag(conn, "requirements", requirement) is None
    assert SourceArchive(conn).evidence(requirement).snapshot.id == snapshot.id
    report = freshness.run(conn, TODAY, fetch=web)  # the same page is no longer a change
    assert report.flagged_requirements == []


# --- log and source constraints ------------------------------------------------------------------


def rejects(conn, error, action):
    with pytest.raises(error), conn.transaction():
        action()


def test_a_system_log_row_has_no_administrator_and_an_admin_row_has_one(conn, ids):
    requirement = add_requirement(conn, ids)
    insert = (
        "INSERT INTO verification_log (requirement_id, admin_id, actor, from_status, to_status) "
        "VALUES (%s, %s, %s, 'verified', 'stale')"
    )
    rejects(
        conn,
        errors.CheckViolation,
        lambda: conn.execute(insert, (requirement, ids["admin"], "system")),
    )
    rejects(
        conn,
        errors.CheckViolation,
        lambda: conn.execute(insert, (requirement, None, "administrator")),
    )
    rejects(conn, errors.CheckViolation, lambda: conn.execute(insert, (requirement, None, "cron")))


@pytest.mark.parametrize(
    "columns, values",
    [
        ("last_hash, last_checked_at", ("not-a-hash", "2026-12-01T10:00:00Z")),
        ("last_hash", (snapshot_hash(PAGE),)),
    ],
    ids=["bad-hash", "check-without-time"],
)
def test_invalid_source_snapshots_are_rejected(conn, columns, values):
    placeholders = ", ".join(["%s"] * len(values))
    rejects(
        conn,
        errors.CheckViolation,
        lambda: conn.execute(
            "INSERT INTO sources (url, title, tier, " + columns + ") "
            "VALUES ('https://example.edu/x', 'X', 1, " + placeholders + ")",
            values,
        ),
    )


# --- command line --------------------------------------------------------------------------------


def test_the_command_line_job_commits_its_changes(database_url, make_schema, monkeypatch):
    """`python -m app.jobs.freshness --today ... --skip-sources` on its own connection."""
    schema = make_schema()
    with psycopg.connect(database_url, options="-c search_path=%s" % schema) as conn:
        migrate_up(conn)
        conn.execute(
            "INSERT INTO universities (name, country) VALUES ('U', 'Kazakhstan');"
            "INSERT INTO programmes (university_id, slug, name, level, field, language, format, "
            "official_url) SELECT id, 'p', 'P', 'master', 'F', 'English', 'online', "
            "'https://example.edu/p' FROM universities;"
            "INSERT INTO sources (url, title, tier) VALUES ('https://example.edu/s', 'S', 1);"
            "INSERT INTO source_snapshots (source_id, content_type, content, content_sha256, "
            "fingerprint) SELECT id, 'text/plain', 'x', encode(sha256('x'), 'hex'), "
            "encode(sha256('x'), 'hex') FROM sources;"
        )
        conn.execute(
            "INSERT INTO requirements (programme_id, source_id, kind, label, operator, value, "
            "pathway, status, verified_at, valid_until, snapshot_id) SELECT p.id, s.id, "
            "'gpa_min', 'GPA', 'gte', '3.0', 'Standard', 'verified', '2026-12-10', '2027-01-31', "
            "ss.id FROM programmes p, sources s JOIN source_snapshots ss ON ss.source_id = s.id"
        )
        conn.commit()

    separator = "&" if "?" in database_url else "?"
    url = database_url + separator + "options=-csearch_path%3D" + schema
    monkeypatch.setenv("DATABASE_URL", url)
    assert freshness.main(["--today", "2027-02-01", "--skip-sources"]) == 0

    with psycopg.connect(database_url, options="-c search_path=%s" % schema) as conn:
        assert conn.execute("SELECT status FROM requirements").fetchone()[0] == "stale"
        assert conn.execute("SELECT actor FROM verification_log").fetchone()[0] == "system"


def test_the_command_line_job_needs_a_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert freshness.main(["--skip-sources"]) == 2
