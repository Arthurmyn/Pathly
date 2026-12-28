import psycopg
import pytest

from helpers import load_migrations, migrate_down, migrate_up

TABLES = {
    "universities",
    "sources",
    "programmes",
    "requirements",
    "deadlines",
    "users",
    "applicant_profiles",
    "reminder_settings",
    "applications",
    "application_checklist_ticks",
    "onboarding_drafts",
    "onboarding_extractions",
    "conversations",
    "messages",
    "eligibility_results",
    "roadmaps",
    "roadmap_tasks",
    "roadmap_task_dependencies",
    "verification_log",
    "knowledge_chunks",
    "source_snapshots",
    "reminders",
}


def _tables(conn, schema):
    rows = conn.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = %s", (schema,)
    ).fetchall()
    return {row[0] for row in rows}


def test_every_migration_has_its_own_version():
    """dbmate keys migrations by the number before the first underscore: two files with the same
    number make `dbmate up` fail on a fresh database."""
    versions = [name.split("_", 1)[0] for name, _, _ in load_migrations()]
    duplicates = sorted({v for v in versions if versions.count(v) > 1})
    assert duplicates == [], "give each migration its own version: %s" % duplicates


def test_every_migration_has_up_and_down():
    migrations = load_migrations()
    assert migrations, "no migration files found"
    for name, up, down in migrations:
        assert up.strip(), "%s has an empty up part" % name
        assert down.strip(), "%s has an empty down part" % name


def test_migrations_apply_to_an_empty_database_and_roll_back(database_url, make_schema):
    schema = make_schema()
    with psycopg.connect(database_url, options="-c search_path=%s" % schema) as conn:
        assert _tables(conn, schema) == set()

        migrate_up(conn)
        assert _tables(conn, schema) == TABLES

        migrate_down(conn)
        assert _tables(conn, schema) == set()

        migrate_up(conn)  # can be applied again after a rollback
        assert _tables(conn, schema) == TABLES


def test_each_migration_rolls_back_on_its_own(database_url, make_schema):
    """Apply and undo each migration in turn: each down part restores the state before its up."""
    schema = make_schema()
    with psycopg.connect(database_url, options="-c search_path=%s" % schema) as conn:
        for _, up, down in load_migrations():
            before = _tables(conn, schema)
            conn.execute(up)
            conn.execute(down)
            assert _tables(conn, schema) == before
            conn.execute(up)  # keep it applied for the next migration


def test_the_enrolled_flag_becomes_the_enrolled_status_and_back(database_url, make_schema):
    """DIP-42 replaces applications.enrolled with a status; both directions keep the fact."""
    schema = make_schema()
    migrations = load_migrations()
    index = next(i for i, (name, _, _) in enumerate(migrations) if "application_status" in name)
    with psycopg.connect(database_url, options="-c search_path=%s" % schema) as conn:
        for _, up, _ in migrations[:index]:
            conn.execute(up)
        conn.execute("INSERT INTO users (email, role) VALUES ('a@example.com', 'applicant')")
        conn.execute("INSERT INTO universities (name, country) VALUES ('U', 'Kazakhstan')")
        for slug, enrolled in (("one", True), ("two", False)):
            conn.execute(
                "INSERT INTO programmes (university_id, slug, name, level, field, language, "
                "format, official_url) SELECT id, %s, %s, 'master', 'F', 'English', 'online', "
                "'https://u.example/' || %s FROM universities",
                (slug, slug, slug),
            )
            conn.execute(
                "INSERT INTO applications (user_id, programme_id, enrolled) "
                "SELECT u.id, p.id, %s FROM users u, programmes p WHERE p.slug = %s",
                (enrolled, slug),
            )
        order = "SELECT %s FROM applications a JOIN programmes p ON p.id = a.programme_id "
        order += "ORDER BY p.slug"

        _, up, down = migrations[index]
        conn.execute(up)
        assert [r[0] for r in conn.execute(order % "a.status")] == ["enrolled", "shortlisted"]
        conn.execute(down)
        assert [r[0] for r in conn.execute(order % "a.enrolled")] == [True, False]


def test_every_foreign_key_has_an_index(conn):
    """Each foreign key's columns are the leading columns of some index (a primary key counts)."""
    missing = conn.execute(
        """
        SELECT c.conrelid::regclass::text AS table_name, c.conname
        FROM pg_constraint c
        JOIN pg_namespace n ON n.oid = c.connamespace
        WHERE c.contype = 'f'
          AND n.nspname = current_schema()
          AND NOT EXISTS (
              SELECT 1 FROM pg_index i
              WHERE i.indrelid = c.conrelid
                AND (i.indkey::int2[])[0:cardinality(c.conkey) - 1] @> c.conkey
                AND (i.indkey::int2[])[0:cardinality(c.conkey) - 1] <@ c.conkey
          )
        ORDER BY 1, 2
        """
    ).fetchall()
    assert missing == []


def test_database_rejects_an_empty_university_name(conn):
    with pytest.raises(psycopg.errors.CheckViolation):
        conn.execute("INSERT INTO universities (name, country) VALUES ('  ', 'Kazakhstan')")
