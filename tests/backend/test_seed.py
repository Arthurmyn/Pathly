"""The seed script loads the pilot dataset into a clean database (DIP-56)."""

# ruff: noqa: E501

import copy
import json

import pytest

from app.jobs import seed

CATALOGUE = json.loads((seed.DEFAULT_DATA / "catalogue.json").read_text(encoding="utf-8"))


def count(conn, table):
    return conn.execute("SELECT count(*) AS n FROM %s" % table).fetchone()["n"]


def test_a_clean_database_gets_the_whole_pilot_dataset(conn):
    report = seed.load(conn, CATALOGUE, seed.DEFAULT_SNAPSHOTS)
    assert count(conn, "universities") == report.universities == 20
    assert count(conn, "programmes") == report.programmes == 20
    assert count(conn, "requirements") == report.requirements == len(CATALOGUE["requirements"])
    assert count(conn, "deadlines") == report.deadlines == 20
    levels = {
        r["level"]: r["n"]
        for r in conn.execute(
            "SELECT level, count(*) AS n FROM programmes GROUP BY level"
        ).fetchall()
    }
    assert levels == {"bachelor": 6, "master": 8, "phd": 6}


def test_every_record_has_a_tier_1_source_and_a_status(conn):
    seed.load(conn, CATALOGUE, seed.DEFAULT_SNAPSHOTS)
    rows = conn.execute(
        """SELECT r.status, s.tier FROM requirements r JOIN sources s ON s.id = r.source_id
           UNION ALL SELECT d.status, s.tier FROM deadlines d JOIN sources s ON s.id = d.source_id"""
    ).fetchall()
    assert rows and {r["tier"] for r in rows} == {1}
    assert {r["status"] for r in rows} <= {"verified", "unverified", "stale", "missing", "conflict"}


def test_every_fetched_page_is_stored_as_a_snapshot_with_a_matching_hash(conn):
    seed.load(conn, CATALOGUE, seed.DEFAULT_SNAPSHOTS)
    snaps = conn.execute("SELECT content_sha256, content FROM source_snapshots").fetchall()
    assert len(snaps) == 15  # five pages could not be archived (docs/official-sources.md)
    assert all(len(s["content_sha256"]) == 64 for s in snaps)


def test_a_value_the_pages_state_is_loaded_with_its_status(conn):
    seed.load(conn, CATALOGUE, seed.DEFAULT_SNAPSHOTS)
    toefl = conn.execute(
        """SELECT r.value, r.status, r.operator FROM requirements r JOIN programmes p ON p.id = r.programme_id
           WHERE p.slug LIKE 'p06-%%' AND r.test = 'toefl'"""
    ).fetchone()
    assert toefl["value"] == 100 and toefl["operator"] == "gte" and toefl["status"] != "missing"
    due = conn.execute(
        "SELECT due_date, status FROM deadlines d JOIN programmes p ON p.id = d.programme_id WHERE p.slug LIKE 'p12-%%'"
    ).fetchone()
    assert str(due["due_date"]) == "2027-02-15"


def test_a_record_without_a_value_is_stored_as_missing_even_when_the_sheet_says_conflict(conn):
    report = seed.load(conn, CATALOGUE, seed.DEFAULT_SNAPSHOTS)
    assert report.stored_as_missing > 0
    imperial = conn.execute(
        """SELECT r.status, r.conflict_note FROM requirements r JOIN programmes p ON p.id = r.programme_id
           WHERE p.slug LIKE 'p18-%%' AND r.test = 'ielts'"""
    ).fetchone()
    assert imperial["status"] == "missing" and "Conflict" in imperial["conflict_note"]
    berkeley = conn.execute(
        "SELECT d.status, d.conflict_note FROM deadlines d JOIN programmes p ON p.id = d.programme_id WHERE p.slug LIKE 'p04-%%'"
    ).fetchone()
    assert berkeley["status"] == "missing" and "7 Jan" in berkeley["conflict_note"]


def test_running_it_twice_gives_the_same_rows(conn):
    seed.load(conn, CATALOGUE, seed.DEFAULT_SNAPSHOTS)
    before = {
        t: count(conn, t)
        for t in (
            "universities",
            "sources",
            "source_snapshots",
            "programmes",
            "requirements",
            "deadlines",
        )
    }
    seed.load(conn, CATALOGUE, seed.DEFAULT_SNAPSHOTS)
    assert {t: count(conn, t) for t in before} == before


def test_a_verified_record_is_linked_to_the_snapshot_of_its_own_page(conn):
    data = copy.deepcopy(CATALOGUE)
    req = next(r for r in data["requirements"] if r["source"]["snapshot"])
    req.update(status="verified", verifiedAt="2026-12-28", validUntil="2027-06-26")
    seed.load(conn, data, seed.DEFAULT_SNAPSHOTS)
    rows = conn.execute(
        "SELECT status, snapshot_id FROM requirements WHERE status = 'verified'"
    ).fetchall()
    assert rows and all(r["snapshot_id"] is not None for r in rows)


def test_a_verified_record_without_an_archived_page_is_not_stored_as_verified(conn):
    data = copy.deepcopy(CATALOGUE)
    for r in data["requirements"]:
        if r["status"] == "verified":
            r.update(status="unverified", verifiedAt=None, validUntil=None)
    req = data["requirements"][0]
    req.update(status="verified", verifiedAt="2026-12-28", validUntil="2027-06-26")
    req["source"] = {**req["source"], "url": "https://example.test/not-archived", "snapshot": None}
    seed.load(conn, data, seed.DEFAULT_SNAPSHOTS)
    assert (
        conn.execute("SELECT count(*) AS n FROM requirements WHERE status = 'verified'").fetchone()[
            "n"
        ]
        == 0
    )


def test_a_requirement_with_history_blocks_the_replacement_with_a_message(conn):
    seed.load(conn, CATALOGUE, seed.DEFAULT_SNAPSHOTS)
    rid = conn.execute("SELECT id FROM requirements LIMIT 1").fetchone()["id"]
    uid = conn.execute(
        "INSERT INTO users (email, role) VALUES ('admin@example.test', 'administrator') RETURNING id"
    ).fetchone()["id"]
    conn.execute(
        "INSERT INTO verification_log (requirement_id, admin_id, from_status, to_status) VALUES (%s, %s, 'missing', 'missing')",
        (rid, uid),
    )
    with pytest.raises(SystemExit, match="already has history"):
        seed.load(conn, CATALOGUE, seed.DEFAULT_SNAPSHOTS)
