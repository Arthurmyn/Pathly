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
    "applications",
    "eligibility_results",
    "roadmaps",
    "roadmap_tasks",
    "roadmap_task_dependencies",
    "verification_log",
    "knowledge_chunks",
    "source_snapshots",
}


def _tables(conn, schema):
    rows = conn.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = %s", (schema,)
    ).fetchall()
    return {row[0] for row in rows}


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
