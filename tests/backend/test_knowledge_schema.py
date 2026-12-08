"""Verification log and knowledge chunks with full-text search (DIP-26)."""

import pytest
from psycopg import errors
from psycopg.types.json import Jsonb

from helpers import add_snapshot

# The retrieval query the advisor will use: verified chunks that match, best first.
SEARCH = """
    SELECT id, ts_rank_cd(search, query) AS rank
    FROM knowledge_chunks, websearch_to_tsquery('english', %s) AS query
    WHERE search @@ query AND status = 'verified'
    ORDER BY rank DESC, id
"""


def rejects(conn, error, action):
    """The statement fails with `error`; a savepoint keeps the test's transaction usable."""
    with pytest.raises(error), conn.transaction():
        action()


def _one(conn, query, params=()):
    return conn.execute(query, params).fetchone()


def add_programme(conn, university, slug):
    return _one(
        conn,
        "INSERT INTO programmes "
        "(university_id, slug, name, level, field, language, format, official_url) "
        "VALUES (%s, %s, %s, 'master', 'Data science', 'English', 'on_campus', "
        "'https://example.edu/' || %s) RETURNING id",
        (university, slug, slug, slug),
    )["id"]


def add_requirement(conn, programme, source):
    return _one(
        conn,
        "INSERT INTO requirements "
        "(programme_id, source_id, kind, label, operator, value, pathway, status, verified_at, "
        "snapshot_id) VALUES (%s, %s, 'gpa_min', 'Minimum GPA', 'gte', %s, 'Standard entry', "
        "'verified', '2026-09-12', %s) RETURNING id",
        (programme, source, Jsonb(3.0), add_snapshot(conn, source)),
    )["id"]


def add_chunk(conn, ids, body, status="verified", programme=None, requirement=None):
    return _one(
        conn,
        "INSERT INTO knowledge_chunks (source_id, programme_id, requirement_id, body, status) "
        "VALUES (%s, %s, %s, %s, %s) RETURNING id",
        (ids["source"], programme, requirement, body, status),
    )["id"]


def log(conn, ids, from_status="unverified", to_status="verified", note=None):
    return _one(
        conn,
        "INSERT INTO verification_log (requirement_id, admin_id, from_status, to_status, note) "
        "VALUES (%s, %s, %s, %s, %s) RETURNING id",
        (ids["requirement"], ids["admin"], from_status, to_status, note),
    )["id"]


def search(conn, text):
    return [row["id"] for row in conn.execute(SEARCH, (text,)).fetchall()]


@pytest.fixture
def ids(conn):
    university = _one(
        conn,
        "INSERT INTO universities (name, country) VALUES ('Example University', 'Kazakhstan') "
        "RETURNING id",
    )["id"]
    programme = add_programme(conn, university, "example-msc-data-science")
    source = _one(
        conn,
        "INSERT INTO sources (url, title, tier) "
        "VALUES ('https://example.edu/msc-ds/requirements', 'Official requirements', 1) "
        "RETURNING id",
    )["id"]
    admin = _one(
        conn,
        "INSERT INTO users (email, role) VALUES ('admin@example.com', 'administrator') "
        "RETURNING id",
    )["id"]
    return {
        "university": university,
        "programme": programme,
        "source": source,
        "requirement": add_requirement(conn, programme, source),
        "admin": admin,
    }


# --- verification log ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "from_status, to_status, note",
    [
        ("unverified", "verified", None),
        ("verified", "verified", "Re-checked on the official page."),
        ("verified", "conflict", "The faculty page says 6.5."),
        ("stale", "missing", None),
    ],
    ids=["verify", "re-verify", "conflict", "missing"],
)
def test_valid_log_entries_are_accepted(conn, ids, from_status, to_status, note):
    entry = log(conn, ids, from_status, to_status, note)
    assert _one(conn, "SELECT at FROM verification_log WHERE id = %s", (entry,))["at"]


@pytest.mark.parametrize(
    "from_status, to_status, note, error",
    [
        ("unverified", "approved", None, errors.CheckViolation),
        ("pending", "verified", None, errors.CheckViolation),
        ("unverified", None, None, errors.NotNullViolation),
        ("unverified", "verified", "  ", errors.CheckViolation),
    ],
    ids=["unknown-new-status", "unknown-old-status", "no-new-status", "empty-note"],
)
def test_invalid_log_entries_are_rejected(conn, ids, from_status, to_status, note, error):
    rejects(conn, error, lambda: log(conn, ids, from_status, to_status, note))


def test_a_log_entry_needs_an_existing_admin(conn, ids):
    ids = dict(ids, admin=-1)
    rejects(conn, errors.ForeignKeyViolation, lambda: log(conn, ids))


@pytest.mark.parametrize(
    "statement, key",
    [
        ("DELETE FROM requirements WHERE id = %s", "requirement"),
        ("DELETE FROM programmes WHERE id = %s", "programme"),
        ("DELETE FROM users WHERE id = %s", "admin"),
    ],
    ids=["requirement", "programme-cascade", "admin"],
)
def test_history_cannot_be_lost_by_a_delete(conn, ids, statement, key):
    log(conn, ids)
    rejects(conn, errors.ForeignKeyViolation, lambda: conn.execute(statement, (ids[key],)))


# --- knowledge chunks ----------------------------------------------------------------------------


def test_the_search_column_is_generated_from_the_body(conn, ids):
    chunk = add_chunk(conn, ids, "Applicants submit their documents before the deadline.")
    row = _one(conn, "SELECT search::text AS search FROM knowledge_chunks WHERE id = %s", (chunk,))
    assert "'deadlin'" in row["search"]
    assert "'document'" in row["search"]
    rejects(
        conn,
        errors.GeneratedAlways,
        lambda: conn.execute(
            "UPDATE knowledge_chunks SET search = to_tsvector('english', 'x') WHERE id = %s",
            (chunk,),
        ),
    )


def test_full_text_search_returns_ranked_results(conn, ids):
    best = add_chunk(
        conn,
        ids,
        "IELTS requirement: an overall IELTS score of 6.5, with IELTS writing at least 6.0. "
        "The IELTS certificate must be valid on the application deadline.",
    )
    weaker = add_chunk(conn, ids, "A language certificate such as IELTS is part of the documents.")
    add_chunk(conn, ids, "Tuition fees are paid each semester.")

    results = conn.execute(SEARCH, ("ielts",)).fetchall()
    assert [row["id"] for row in results] == [best, weaker]
    assert results[0]["rank"] > results[1]["rank"] > 0
    # Every word of the query must match (AND), so only the passage that has both is returned.
    assert search(conn, "IELTS writing") == [best]


def test_search_matches_word_forms_and_phrases(conn, ids):
    deadline = add_chunk(conn, ids, "The application deadline is 15 January 2027.")
    fees = add_chunk(conn, ids, "Tuition fees are paid each semester.")

    assert search(conn, "deadlines") == [deadline]
    assert search(conn, "applications deadline") == [deadline]
    assert search(conn, '"deadline is"') == [deadline]
    assert search(conn, "tuition -deadline") == [fees]
    assert search(conn, "scholarship") == []


def test_search_ignores_chunks_that_are_not_verified(conn, ids):
    verified = add_chunk(conn, ids, "The application deadline is 15 January 2027.")
    add_chunk(conn, ids, "The application deadline is 1 February 2027.", status="conflict")
    add_chunk(conn, ids, "The application deadline was 10 January 2026.", status="stale")
    assert search(conn, "application deadline") == [verified]


def test_search_uses_the_gin_index(conn, ids):
    for n in range(50):
        add_chunk(conn, ids, "Passage %d about tuition fees and housing." % n)
    add_chunk(conn, ids, "The application deadline is 15 January 2027.")
    conn.execute("ANALYZE knowledge_chunks")
    conn.execute("SET LOCAL enable_seqscan = off")
    plan = "\n".join(
        row["QUERY PLAN"] for row in conn.execute("EXPLAIN " + SEARCH, ("deadline",)).fetchall()
    )
    assert "knowledge_chunks_search_idx" in plan


def test_a_chunk_can_link_a_programme_and_its_requirement(conn, ids):
    add_chunk(
        conn, ids, "Minimum GPA is 3.0.", programme=ids["programme"], requirement=ids["requirement"]
    )
    add_chunk(conn, ids, "General admission rules.")


def test_a_chunk_cannot_link_a_requirement_of_another_programme(conn, ids):
    other = add_programme(conn, ids["university"], "example-msc-statistics")
    rejects(
        conn,
        errors.ForeignKeyViolation,
        lambda: add_chunk(
            conn, ids, "Minimum GPA is 3.0.", programme=other, requirement=ids["requirement"]
        ),
    )


def test_a_chunk_with_a_requirement_names_the_programme(conn, ids):
    rejects(
        conn,
        errors.CheckViolation,
        lambda: add_chunk(conn, ids, "Minimum GPA is 3.0.", requirement=ids["requirement"]),
    )


@pytest.mark.parametrize(
    "body, status, error",
    [
        ("  ", "verified", errors.CheckViolation),
        (None, "verified", errors.NotNullViolation),
        ("Text.", "approved", errors.CheckViolation),
    ],
    ids=["empty-body", "no-body", "unknown-status"],
)
def test_invalid_chunks_are_rejected(conn, ids, body, status, error):
    rejects(conn, error, lambda: add_chunk(conn, ids, body, status))


def test_deleting_the_requirement_keeps_the_chunk(conn, ids):
    chunk = add_chunk(
        conn, ids, "Minimum GPA is 3.0.", programme=ids["programme"], requirement=ids["requirement"]
    )
    conn.execute("DELETE FROM requirements WHERE id = %s", (ids["requirement"],))
    row = _one(
        conn, "SELECT programme_id, requirement_id FROM knowledge_chunks WHERE id = %s", (chunk,)
    )
    assert row == {"programme_id": ids["programme"], "requirement_id": None}


def test_deleting_the_programme_removes_its_chunks(conn, ids):
    add_chunk(
        conn, ids, "Minimum GPA is 3.0.", programme=ids["programme"], requirement=ids["requirement"]
    )
    conn.execute("DELETE FROM programmes WHERE id = %s", (ids["programme"],))
    assert _one(conn, "SELECT count(*) AS n FROM knowledge_chunks")["n"] == 0


def test_a_source_used_by_a_chunk_cannot_be_deleted(conn, ids):
    # A source used only by the chunk (the fixture's source also has a requirement and snapshot).
    source = _one(
        conn,
        "INSERT INTO sources (url, title, tier) VALUES ('https://example.edu/bare', 'Bare', 1) "
        "RETURNING id",
    )["id"]
    add_chunk(conn, dict(ids, source=source), "General admission rules.")
    rejects(
        conn,
        errors.ForeignKeyViolation,
        lambda: conn.execute("DELETE FROM sources WHERE id = %s", (source,)),
    )
