"""Knowledge chunk builder and verified-only full-text retrieval (DIP-47)."""

from datetime import date, timedelta

import pytest
from psycopg import errors
from psycopg.types.json import Jsonb

from app.domain.knowledge import build_chunk, chunk_text, is_usable
from app.domain.records import DataStatus, Deadline, Requirement, Source
from app.jobs import knowledge as knowledge_job
from app.services import knowledge
from helpers import add_snapshot

TODAY = date(2026, 12, 10)
VERIFIED_AT = date(2026, 11, 20)
SUBJECT = "MSc Data Science (Example University)"
TIER1 = Source("https://example.edu/admissions", "Admissions", 1)
TIER2 = Source("https://news.example/post", "News", 2)


def _one(conn, query, params=()):
    return conn.execute(query, params).fetchone()


# --- the pure rules ---------------------------------------------------------------------------


def requirement(status="verified", **changes):
    row = dict(
        kind="language_min",
        label="IELTS",
        operator="gte",
        value=6.5,
        pathway="Standard entry",
        status=DataStatus(status),
        source=TIER1,
        verified_at=VERIFIED_AT,
        valid_until=TODAY + timedelta(days=30),
        test="ielts",
        section_min=6.0,
    )
    row.update(changes)
    return Requirement(**row)


def deadline(status="verified", **changes):
    row = dict(
        kind="application",
        label="Application deadline",
        operator="lte",
        due_date=date(2027, 2, 1),
        pathway="Standard entry",
        status=DataStatus(status),
        source=TIER1,
        verified_at=VERIFIED_AT,
        valid_until=date(2027, 8, 31),
    )
    row.update(changes)
    return Deadline(**row)


def test_the_text_of_a_requirement_and_a_deadline():
    assert chunk_text(SUBJECT, requirement()) == (
        "MSc Data Science (Example University). Standard entry: "
        "IELTS at least 6.5, no section below 6."
    )
    assert chunk_text(SUBJECT, deadline()) == (
        "MSc Data Science (Example University). Standard entry: "
        "Application deadline, by 1 February 2027."
    )


def test_a_chunk_carries_its_source_and_dates():
    draft = build_chunk("requirement", 7, 3, SUBJECT, requirement(), TODAY)
    assert (draft.record_id, draft.source_id) == (7, 3)
    assert draft.verified_at == VERIFIED_AT and draft.valid_until == TODAY + timedelta(days=30)


@pytest.mark.parametrize("status", ["unverified", "stale", "missing", "conflict"])
def test_no_chunk_for_a_record_that_is_not_verified(status):
    changes = {"value": None} if status == "missing" else {}
    extra = {"conflict_note": "Two pages disagree"} if status == "conflict" else {}
    assert (
        build_chunk("requirement", 1, 1, SUBJECT, requirement(status, **changes, **extra), TODAY)
        is None
    )
    changes = {"due_date": None} if status == "missing" else {}
    assert (
        build_chunk("deadline", 1, 1, SUBJECT, deadline(status, **changes, **extra), TODAY) is None
    )


def test_the_validity_window_ends_on_its_last_day():
    last = requirement(valid_until=TODAY)
    assert build_chunk("requirement", 1, 1, SUBJECT, last, TODAY) is not None
    assert build_chunk("requirement", 1, 1, SUBJECT, last, TODAY + timedelta(days=1)) is None


def test_the_default_window_applies_when_valid_until_is_not_set():
    open_ended = requirement(valid_until=None, verified_at=TODAY - timedelta(days=180))
    assert is_usable(open_ended, TODAY)  # 180 days after verification is the last valid day
    assert not is_usable(open_ended, TODAY + timedelta(days=1))
    # A deadline is valid to the end of its admission cycle (31 August).
    cycle = deadline(valid_until=None, due_date=date(2027, 2, 1))
    assert is_usable(cycle, date(2027, 8, 31)) and not is_usable(cycle, date(2027, 9, 1))


def test_a_verified_record_from_a_tier_2_source_is_not_verified():
    assert not is_usable(requirement(source=TIER2), TODAY)


# --- the database -----------------------------------------------------------------------------


@pytest.fixture
def ids(conn):
    university = _one(
        conn,
        "INSERT INTO universities (name, country) VALUES ('Example University', 'Kazakhstan') "
        "RETURNING id",
    )["id"]

    def programme(slug, name):
        return _one(
            conn,
            "INSERT INTO programmes (university_id, slug, name, level, field, language, format, "
            "official_url) VALUES (%s, %s, %s, 'master', 'Data', 'English', 'on_campus', "
            "'https://example.edu/' || %s) RETURNING id",
            (university, slug, name, slug),
        )["id"]

    tier1 = _one(
        conn,
        "INSERT INTO sources (url, title, tier) VALUES ('https://example.edu/admissions', "
        "'Admissions', 1) RETURNING id",
    )["id"]
    tier2 = _one(
        conn,
        "INSERT INTO sources (url, title, tier) VALUES ('https://news.example/post', 'News', 2) "
        "RETURNING id",
    )["id"]
    add_snapshot(conn, tier1)
    return {
        "programme": programme("msc-ds", "MSc Data Science"),
        "other": programme("msc-ai", "MSc Artificial Intelligence"),
        "tier1": tier1,
        "tier2": tier2,
    }


def add_requirement(conn, ids, label="IELTS", value=6.5, status="verified", source="tier1", **kw):
    row = {
        "programme": ids["programme"],
        "kind": "language_min",
        "test": "ielts",
        "verified_at": VERIFIED_AT,
        "valid_until": TODAY + timedelta(days=30),
    }
    row.update(kw)
    verified = status in ("verified", "stale")
    return _one(
        conn,
        "INSERT INTO requirements (programme_id, source_id, kind, label, operator, value, test, "
        "section_min, pathway, status, verified_at, valid_until, conflict_note, snapshot_id) "
        "VALUES (%s, %s, %s, %s, 'gte', %s, %s, NULL, 'Standard entry', %s, %s, %s, %s, "
        "CASE WHEN %s THEN (SELECT max(id) FROM source_snapshots WHERE source_id = %s) END) "
        "RETURNING id",
        (
            row["programme"],
            ids[source],
            row["kind"],
            label,
            None if status == "missing" else Jsonb(value),
            row["test"],
            status,
            row["verified_at"] if verified else None,
            row["valid_until"] if verified else None,
            "Two pages disagree" if status == "conflict" else None,
            status == "verified",
            ids[source],
        ),
    )["id"]


def add_deadline(conn, ids, label="Application deadline", status="verified", source="tier1", **kw):
    verified = status in ("verified", "stale")
    return _one(
        conn,
        "INSERT INTO deadlines (programme_id, source_id, kind, label, operator, due_date, "
        "pathway, status, verified_at, valid_until, conflict_note) "
        "VALUES (%s, %s, 'application', %s, 'lte', %s, 'Standard entry', %s, %s, %s, %s) "
        "RETURNING id",
        (
            kw.get("programme", ids["programme"]),
            ids[source],
            label,
            None if status == "missing" else date(2027, 2, 1),
            status,
            VERIFIED_AT if verified else None,
            kw.get("valid_until", date(2027, 8, 31)) if verified else None,
            "Two pages disagree" if status == "conflict" else None,
        ),
    )["id"]


def texts(passages):
    return [p.text for p in passages]


def test_sync_builds_one_chunk_per_verified_record_with_source_and_dates(conn, ids):
    req = add_requirement(conn, ids)
    dead = add_deadline(conn, ids)
    report = knowledge.sync(conn, TODAY)
    assert (report.created, report.updated, report.removed) == (2, 0, 0)
    rows = conn.execute(
        "SELECT * FROM knowledge_chunks WHERE built ORDER BY requirement_id NULLS LAST"
    ).fetchall()
    assert [(r["requirement_id"], r["deadline_id"]) for r in rows] == [(req, None), (None, dead)]
    for row in rows:
        assert row["source_id"] == ids["tier1"] and row["status"] == "verified"
        assert row["programme_id"] == ids["programme"] and row["verified_at"] == VERIFIED_AT
    assert rows[0]["valid_until"] == TODAY + timedelta(days=30)
    assert rows[1]["valid_until"] == date(2027, 8, 31)


def test_sync_is_idempotent_and_follows_changes(conn, ids):
    req = add_requirement(conn, ids)
    knowledge.sync(conn, TODAY)
    again = knowledge.sync(conn, TODAY)
    assert (again.created, again.updated, again.unchanged, again.removed) == (0, 0, 1, 0)
    conn.execute("UPDATE requirements SET value = %s WHERE id = %s", (Jsonb(7.0), req))
    changed = knowledge.sync(conn, TODAY)
    assert changed.updated == 1
    body = _one(conn, "SELECT body FROM knowledge_chunks WHERE requirement_id = %s", (req,))["body"]
    assert "7" in body and "6.5" not in body


def test_search_finds_verified_chunks_with_their_citation(conn, ids):
    add_requirement(conn, ids)
    add_deadline(conn, ids)
    knowledge.sync(conn, TODAY)
    found = knowledge.search(conn, "IELTS", TODAY)
    assert len(found) == 1 and "IELTS at least 6.5" in found[0].text
    p = found[0]
    assert (p.source_url, p.source_tier, p.verified_at) == (
        "https://example.edu/admissions",
        1,
        VERIFIED_AT,
    )
    assert p.valid_until == TODAY + timedelta(days=30) and p.kind == "requirement"
    assert texts(knowledge.search(conn, "application deadlines", TODAY))[0].endswith(
        "1 February 2027."
    )


def test_search_is_best_first_scoped_and_limited(conn, ids):
    add_requirement(conn, ids, label="IELTS")
    add_requirement(conn, ids, label="TOEFL", value=90, test="toefl")
    add_requirement(conn, ids, label="IELTS", programme=ids["other"])
    knowledge.sync(conn, TODAY)
    assert len(knowledge.search(conn, "IELTS", TODAY)) == 2
    assert len(knowledge.search(conn, "IELTS", TODAY, programme_id=ids["programme"])) == 1
    assert len(knowledge.search(conn, "IELTS", TODAY, limit=1)) == 1
    assert knowledge.search(conn, "IELTS", TODAY, limit=0) == []
    assert knowledge.search(conn, "   ", TODAY) == []
    assert knowledge.search(conn, "the and of", TODAY) == []


# --- done when: a record that is not Verified is never returned -------------------------------

NOT_VERIFIED = ["unverified", "stale", "missing", "conflict"]


@pytest.mark.parametrize("status", NOT_VERIFIED)
def test_a_record_that_is_not_verified_gets_no_chunk_and_is_never_returned(conn, ids, status):
    source = "tier2" if status == "unverified" else "tier1"
    add_requirement(conn, ids, status=status, source=source)
    add_deadline(conn, ids, status=status, source=source)
    report = knowledge.sync(conn, TODAY)
    assert report.created == 0
    assert knowledge.search(conn, "IELTS or deadline or February", TODAY) == []


@pytest.mark.parametrize("status", NOT_VERIFIED)
def test_a_chunk_made_while_verified_is_not_returned_once_the_record_changes(conn, ids, status):
    """The chunk is NOT re-synced: retrieval itself checks the live record."""
    req = add_requirement(conn, ids)
    dead = add_deadline(conn, ids)
    knowledge.sync(conn, TODAY)
    assert len(knowledge.search(conn, "IELTS or deadline", TODAY)) == 2
    note = "Two pages disagree" if status == "conflict" else None
    value = None if status == "missing" else Jsonb(6.5)
    due = None if status == "missing" else date(2027, 2, 1)
    conn.execute(
        "UPDATE requirements SET status = %s, value = %s, verified_at = NULL, valid_until = NULL, "
        "conflict_note = %s, snapshot_id = NULL WHERE id = %s",
        (status, value, note, req),
    )
    conn.execute(
        "UPDATE deadlines SET status = %s, due_date = %s, verified_at = NULL, valid_until = NULL, "
        "conflict_note = %s WHERE id = %s",
        (status, due, note, dead),
    )
    assert conn.execute("SELECT count(*) AS n FROM knowledge_chunks").fetchone()["n"] == 2
    assert knowledge.search(conn, "IELTS or deadline or February", TODAY) == []


def test_a_chunk_is_not_returned_after_its_validity_window(conn, ids):
    add_requirement(conn, ids)
    add_deadline(conn, ids)
    knowledge.sync(conn, TODAY)
    last = TODAY + timedelta(days=30)
    assert len(knowledge.search(conn, "IELTS", last)) == 1  # the last valid day still counts
    assert knowledge.search(conn, "IELTS", last + timedelta(days=1)) == []


def test_the_live_window_is_checked_even_if_the_chunk_row_says_otherwise(conn, ids):
    req = add_requirement(conn, ids)
    knowledge.sync(conn, TODAY)
    conn.execute("UPDATE knowledge_chunks SET valid_until = NULL WHERE requirement_id = %s", (req,))
    far = TODAY + timedelta(days=31)  # the record expired; the chunk row has no end date
    assert knowledge.search(conn, "IELTS", far) == []


def test_a_forged_verified_chunk_of_an_unverified_record_is_not_returned(conn, ids):
    req = add_requirement(conn, ids, status="unverified", source="tier2")
    conn.execute(
        "INSERT INTO knowledge_chunks (source_id, programme_id, requirement_id, body, status, "
        "verified_at, valid_until, built) VALUES (%s, %s, %s, %s, 'verified', %s, %s, true)",
        (
            ids["tier2"],
            ids["programme"],
            req,
            "MSc Data Science (Example University). Standard entry: IELTS at least 6.5.",
            VERIFIED_AT,
            TODAY + timedelta(days=30),
        ),
    )
    assert knowledge.search(conn, "IELTS", TODAY) == []


def test_a_verified_record_of_a_tier_2_source_is_not_returned(conn, ids):
    req = add_requirement(conn, ids)
    knowledge.sync(conn, TODAY)
    snapshot = add_snapshot(conn, ids["tier2"])
    conn.execute(
        "UPDATE requirements SET source_id = %s, snapshot_id = %s WHERE id = %s",
        (ids["tier2"], snapshot, req),
    )
    assert knowledge.search(conn, "IELTS", TODAY) == []


def test_a_chunk_that_no_longer_says_what_the_record_says_is_not_returned(conn, ids):
    req = add_requirement(conn, ids)
    knowledge.sync(conn, TODAY)
    conn.execute("UPDATE requirements SET value = %s WHERE id = %s", (Jsonb(8.0), req))
    assert knowledge.search(conn, "IELTS", TODAY) == []  # not synced yet: the old text is withheld
    knowledge.sync(conn, TODAY)
    assert "8" in knowledge.search(conn, "IELTS", TODAY)[0].text


def test_hand_made_and_orphan_chunks_are_not_returned(conn, ids):
    conn.execute(
        "INSERT INTO knowledge_chunks (source_id, programme_id, body, status) "
        "VALUES (%s, %s, 'IELTS 6.5 is the usual level.', 'verified')",
        (ids["tier1"], ids["programme"]),
    )
    assert knowledge.search(conn, "IELTS", TODAY) == []


def test_sync_removes_chunks_of_records_that_stopped_being_verified_or_were_deleted(conn, ids):
    req = add_requirement(conn, ids)
    dead = add_deadline(conn, ids)
    knowledge.sync(conn, TODAY)
    conn.execute("UPDATE requirements SET status = 'stale' WHERE id = %s", (req,))
    conn.execute("DELETE FROM deadlines WHERE id = %s", (dead,))
    report = knowledge.sync(conn, TODAY)
    assert report.removed == 2
    assert conn.execute("SELECT count(*) AS n FROM knowledge_chunks").fetchone()["n"] == 0


def test_sync_removes_chunks_after_the_window_ends(conn, ids):
    add_requirement(conn, ids)
    knowledge.sync(conn, TODAY)
    assert knowledge.sync(conn, TODAY + timedelta(days=31)).removed == 1


def test_sync_for_one_programme_leaves_the_others(conn, ids):
    add_requirement(conn, ids)
    add_requirement(conn, ids, programme=ids["other"])
    knowledge.sync(conn, TODAY)
    conn.execute("UPDATE requirements SET status = 'stale'")
    knowledge.sync(conn, TODAY, programme_id=ids["programme"])
    left = conn.execute("SELECT programme_id FROM knowledge_chunks").fetchall()
    assert [r["programme_id"] for r in left] == [ids["other"]]


# --- schema -----------------------------------------------------------------------------------


def rejects(conn, error, action):
    with pytest.raises(error), conn.transaction():
        action()


def test_one_built_chunk_per_record_and_one_record_per_chunk(conn, ids):
    req = add_requirement(conn, ids)
    dead = add_deadline(conn, ids)
    knowledge.sync(conn, TODAY)
    insert = (
        "INSERT INTO knowledge_chunks (source_id, programme_id, requirement_id, deadline_id, "
        "body, status, verified_at, built) VALUES (%s, %s, %s, %s, 'x', 'verified', %s, true)"
    )
    args = (ids["tier1"], ids["programme"])
    rejects(
        conn, errors.UniqueViolation, lambda: conn.execute(insert, (*args, req, None, VERIFIED_AT))
    )
    rejects(
        conn, errors.CheckViolation, lambda: conn.execute(insert, (*args, req, dead, VERIFIED_AT))
    )
    rejects(
        conn,
        errors.CheckViolation,
        lambda: conn.execute(insert, (*args, None, None, None)),
    )


def test_a_chunks_deadline_belongs_to_its_programme(conn, ids):
    dead = add_deadline(conn, ids)
    rejects(
        conn,
        errors.ForeignKeyViolation,
        lambda: conn.execute(
            "INSERT INTO knowledge_chunks (source_id, programme_id, deadline_id, body, status) "
            "VALUES (%s, %s, %s, 'x', 'verified')",
            (ids["tier1"], ids["other"], dead),
        ),
    )


def test_the_job_command_line_needs_a_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert knowledge_job.main([]) == 2
