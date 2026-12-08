"""Source archive (DIP-32): snapshots with retrieval time and SHA-256, traced from requirements."""

import hashlib

import pytest
from psycopg import errors
from psycopg.types.json import Jsonb

from app.domain.freshness import snapshot_hash
from app.domain.verification import TransitionError
from app.jobs.fetch import MAX_BYTES, Document, FetchError
from app.services.source_archive import SourceArchive, SourceNotFound
from app.services.verification import VerificationService

URL = "https://example.edu/msc-ds/admission"
PAGE = b"<html><body><h1>MSc Data Science</h1><p>IELTS 6.5</p></body></html>"
PDF = b"%PDF-1.7\n1 0 obj << /Type /Catalog >> endobj\n%%EOF"


def _one(conn, query, params=()):
    return conn.execute(query, params).fetchone()


def rejects(conn, error, action):
    with pytest.raises(error), conn.transaction():
        action()


def add_requirement(conn, ids, source=None):
    return _one(
        conn,
        "INSERT INTO requirements (programme_id, source_id, kind, label, operator, value, "
        "pathway, status) VALUES (%s, %s, 'gpa_min', 'Minimum GPA', 'gte', %s, "
        "'Standard entry', 'unverified') RETURNING id",
        (ids["programme"], source or ids["source"], Jsonb(3.0)),
    )["id"]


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
    source = _one(
        conn,
        "INSERT INTO sources (url, title, tier) VALUES (%s, 'Admission page', 1) RETURNING id",
        (URL,),
    )["id"]
    other = _one(
        conn,
        "INSERT INTO sources (url, title, tier) "
        "VALUES ('https://example.edu/handbook.pdf', 'Handbook', 1) RETURNING id",
    )["id"]
    admin = _one(
        conn,
        "INSERT INTO users (email, role) VALUES ('admin@example.com', 'administrator') "
        "RETURNING id",
    )["id"]
    return {"programme": programme, "source": source, "other": other, "admin": admin}


@pytest.fixture
def archive(conn):
    return SourceArchive(conn)


# --- storing snapshots ---------------------------------------------------------------------------


def test_a_page_is_stored_with_its_date_and_hashes(conn, ids, archive):
    snapshot = archive.store(ids["source"], PAGE, "Text/HTML; charset=utf-8")

    assert snapshot.source_id == ids["source"]
    assert snapshot.retrieved_at is not None
    assert snapshot.content_type == "text/html"
    assert snapshot.content_sha256 == hashlib.sha256(PAGE).hexdigest()
    assert snapshot.fingerprint == snapshot_hash(PAGE)
    assert snapshot.size == len(PAGE)
    assert archive.content(snapshot.id) == Document(PAGE, "text/html")
    source = _one(
        conn, "SELECT last_hash, last_checked_at FROM sources WHERE id = %s", (ids["source"],)
    )
    assert (source["last_hash"], source["last_checked_at"]) == (
        snapshot.fingerprint,
        snapshot.retrieved_at,
    )


def test_a_file_is_stored_as_it_is(ids, archive):
    snapshot = archive.store(ids["other"], PDF, "application/pdf")
    assert archive.content(snapshot.id) == Document(PDF, "application/pdf")
    assert snapshot.content_sha256 == hashlib.sha256(PDF).hexdigest()


def test_archive_downloads_the_source_url(ids, archive):
    requested = []

    def fetch(url):
        requested.append(url)
        return Document(PAGE, "text/html")

    snapshot = archive.archive(ids["source"], fetch=fetch)
    assert requested == [URL]
    assert archive.latest(ids["source"]) == snapshot


def test_a_failed_download_stores_nothing(ids, archive):
    def fetch(url):
        raise FetchError("timed out")

    with pytest.raises(FetchError):
        archive.archive(ids["source"], fetch=fetch)
    assert archive.latest(ids["source"]) is None


def test_the_latest_snapshot_is_the_newest(conn, ids, archive):
    first = archive.store(ids["source"], PAGE, "text/html")
    conn.execute(
        "UPDATE source_snapshots SET retrieved_at = retrieved_at - interval '30 days' "
        "WHERE id = %s",
        (first.id,),
    )
    second = archive.store(ids["source"], PAGE.replace(b"6.5", b"7.0"), "text/html")
    assert archive.latest(ids["source"]).id == second.id
    assert archive.latest(ids["other"]) is None


@pytest.mark.parametrize(
    "content, error",
    [(b"", ValueError), (b"x" * (MAX_BYTES + 1), ValueError)],
    ids=["empty", "too-large"],
)
def test_invalid_content_is_refused(ids, archive, content, error):
    with pytest.raises(error):
        archive.store(ids["source"], content, "text/html")


def test_an_unknown_source_is_reported(archive):
    with pytest.raises(SourceNotFound):
        archive.store(-1, PAGE, "text/html")
    with pytest.raises(SourceNotFound):
        archive.archive(-1, fetch=lambda url: Document(PAGE, "text/html"))


def _insert_snapshot(conn, source, content, sha256, content_type="text/html"):
    conn.execute(
        "INSERT INTO source_snapshots (source_id, content_type, content, content_sha256, "
        "fingerprint) VALUES (%s, %s, %s, %s, %s)",
        (source, content_type, content, sha256, snapshot_hash(content or b"x")),
    )


@pytest.mark.parametrize(
    "content, sha256, content_type",
    [
        (PAGE, hashlib.sha256(b"other").hexdigest(), "text/html"),
        (PAGE, "0" * 64, "text/html"),
        (b"", hashlib.sha256(b"").hexdigest(), "text/html"),
        (PAGE, hashlib.sha256(PAGE).hexdigest(), "html"),
    ],
    ids=["hash-of-other-content", "made-up-hash", "empty-content", "bad-content-type"],
)
def test_the_database_checks_content_and_hash(conn, ids, content, sha256, content_type):
    rejects(
        conn,
        errors.CheckViolation,
        lambda: _insert_snapshot(conn, ids["source"], content, sha256, content_type),
    )


def test_a_source_with_snapshots_cannot_be_deleted(conn, ids, archive):
    archive.store(ids["other"], PDF, "application/pdf")
    rejects(
        conn,
        errors.ForeignKeyViolation,
        lambda: conn.execute("DELETE FROM sources WHERE id = %s", (ids["other"],)),
    )


# --- tracing Verified requirements ---------------------------------------------------------------


def test_verifying_needs_an_archived_page(conn, ids, archive):
    requirement = add_requirement(conn, ids)
    service = VerificationService(conn)
    with pytest.raises(TransitionError, match="Archive"):
        service.change_status(requirement, "verified", ids["admin"])
    assert archive.evidence(requirement) is None

    snapshot = archive.store(ids["source"], PAGE, "text/html")
    service.change_status(requirement, "verified", ids["admin"])

    evidence = archive.evidence(requirement)
    assert evidence.status == "verified"
    assert (evidence.source_url, evidence.source_tier) == (URL, 1)
    assert evidence.snapshot == snapshot


def test_verifying_uses_the_latest_snapshot_of_the_own_source(conn, ids, archive):
    requirement = add_requirement(conn, ids)
    archive.store(ids["other"], PDF, "application/pdf")  # another source: not used
    old = archive.store(ids["source"], PAGE, "text/html")
    conn.execute(
        "UPDATE source_snapshots SET retrieved_at = retrieved_at - interval '1 day' WHERE id = %s",
        (old.id,),
    )
    new = archive.store(ids["source"], PAGE.replace(b"6.5", b"7.0"), "text/html")
    VerificationService(conn).change_status(requirement, "verified", ids["admin"])
    assert archive.evidence(requirement).snapshot.id == new.id


def test_stale_and_conflict_keep_the_snapshot_and_unverified_drops_it(conn, ids, archive):
    requirement = add_requirement(conn, ids)
    snapshot = archive.store(ids["source"], PAGE, "text/html")
    service = VerificationService(conn)
    service.change_status(requirement, "verified", ids["admin"])

    service.change_status(requirement, "stale", ids["admin"])
    assert archive.evidence(requirement).snapshot.id == snapshot.id
    service.change_status(requirement, "conflict", ids["admin"], note="Two pages disagree.")
    assert archive.evidence(requirement).snapshot.id == snapshot.id
    service.change_status(requirement, "unverified", ids["admin"])
    assert archive.evidence(requirement) is None


def test_the_database_refuses_a_verified_requirement_without_a_snapshot(conn, ids):
    requirement = add_requirement(conn, ids)
    rejects(
        conn,
        errors.CheckViolation,
        lambda: conn.execute(
            "UPDATE requirements SET status = 'verified', verified_at = '2026-12-10' WHERE id = %s",
            (requirement,),
        ),
    )


def test_a_snapshot_of_another_source_cannot_be_linked(conn, ids, archive):
    requirement = add_requirement(conn, ids)
    foreign = archive.store(ids["other"], PDF, "application/pdf")
    rejects(
        conn,
        errors.ForeignKeyViolation,
        lambda: conn.execute(
            "UPDATE requirements SET snapshot_id = %s WHERE id = %s", (foreign.id, requirement)
        ),
    )


def test_a_snapshot_in_use_cannot_be_deleted(conn, ids, archive):
    requirement = add_requirement(conn, ids)
    snapshot = archive.store(ids["source"], PAGE, "text/html")
    VerificationService(conn).change_status(requirement, "verified", ids["admin"])
    rejects(
        conn,
        errors.ForeignKeyViolation,
        lambda: conn.execute("DELETE FROM source_snapshots WHERE id = %s", (snapshot.id,)),
    )


def test_every_verified_requirement_traces_to_a_stored_snapshot(conn, ids, archive):
    archive.store(ids["source"], PAGE, "text/html")
    archive.store(ids["other"], PDF, "application/pdf")
    service = VerificationService(conn)
    verified = []
    for source in (ids["source"], ids["source"], ids["other"]):
        requirement = add_requirement(conn, ids, source=source)
        service.change_status(requirement, "verified", ids["admin"])
        verified.append(requirement)
    add_requirement(conn, ids)  # an Unverified one needs no snapshot

    untraced = _one(
        conn,
        "SELECT count(*) AS n FROM requirements r "
        "LEFT JOIN source_snapshots ss ON ss.id = r.snapshot_id AND ss.source_id = r.source_id "
        "WHERE r.status = 'verified' AND ss.id IS NULL",
    )["n"]
    assert untraced == 0
    for requirement in verified:
        evidence = archive.evidence(requirement)
        stored = archive.content(evidence.snapshot.id)
        assert hashlib.sha256(stored.content).hexdigest() == evidence.snapshot.content_sha256
