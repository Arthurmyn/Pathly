"""Backup, restore test and health check scripts (DIP-78), run against a real PostgreSQL."""

import http.server
import os
import shutil
import subprocess
import sys
import threading
import uuid
from pathlib import Path
from urllib.parse import parse_qs, urlparse, urlunparse

import psycopg
import pytest

ROOT = Path(__file__).resolve().parents[2]
BACKUP = ROOT / "deploy" / "backup"
sys.path.insert(0, str(ROOT / "tests" / "backend"))
from helpers import migrate_up  # noqa: E402


def tool_dir():
    """The directory of pg_dump and friends, or a skip when there is none.

    The tools must be of the server's major version: pg_dump 18 writes `SET transaction_timeout`,
    which a PostgreSQL 16 server refuses on restore. CI therefore sets BACKUP_TEST_EXEC to run
    them inside the server's own container (`docker exec -i CONTAINER`)."""
    if os.environ.get("BACKUP_TEST_EXEC"):
        return None
    directory = os.environ.get("PG_BIN") or (str(Path(shutil.which("pg_dump")).parent) if shutil.which("pg_dump") else None)
    if not directory or not (Path(directory) / "pg_restore").exists():
        pytest.skip("PostgreSQL client tools are not installed")
    return directory


@pytest.fixture
def database():
    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to run the backup tests")
    parts = urlparse(url)
    name = "pathly_backup_" + uuid.uuid4().hex[:8]
    with psycopg.connect(url, autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{name}"')
    own = urlunparse(parts._replace(path="/" + name))
    with psycopg.connect(own, autocommit=True) as conn:
        migrate_up(conn)
        conn.execute("INSERT INTO universities (name, country) VALUES ('Test U', 'Testland')")
    yield own, name, parts
    with psycopg.connect(url, autocommit=True) as admin:
        admin.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        admin.execute(f'DROP DATABASE IF EXISTS "{name}_restore_check" WITH (FORCE)')


def run(script, *args, database, backups, check=True):
    own, name, parts = database
    env = {
        **os.environ,
        "PG_EXEC": os.environ.get("BACKUP_TEST_EXEC", ""),
        "PG_BIN": tool_dir() or "",
        "PGHOST": parts.hostname or parse_qs(parts.query).get("host", ["localhost"])[0],
        "PGPORT": str(parts.port or 5432),
        "PGPASSWORD": parts.password or "",
        "POSTGRES_USER": parts.username or "postgres",
        "POSTGRES_DB": name,
        "BACKUP_DIR": str(backups),
    }
    result = subprocess.run(["bash", str(BACKUP / script), *args], env=env, capture_output=True, text=True)
    if check:
        assert result.returncode == 0, result.stdout + result.stderr
    return result


def test_a_backup_is_made_checked_and_can_be_restored(database, tmp_path):
    run("backup.sh", database=database, backups=tmp_path)
    (dump,) = tmp_path.glob("pathly-*.dump")
    counts = Path(str(dump) + ".counts").read_text()
    assert "universities|1" in counts.splitlines()
    run("check-backup.sh", database=database, backups=tmp_path)
    done = run("restore-test.sh", database=database, backups=tmp_path)
    assert "restore test ok" in done.stdout


def test_a_restore_brings_back_deleted_data(database, tmp_path):
    run("backup.sh", database=database, backups=tmp_path)
    (dump,) = tmp_path.glob("pathly-*.dump")
    with psycopg.connect(database[0], autocommit=True) as conn:
        conn.execute("TRUNCATE universities CASCADE")
    refused = run("restore.sh", str(dump), database=database, backups=tmp_path, check=False)
    assert refused.returncode != 0 and "--yes" in refused.stderr
    run("restore.sh", str(dump), "--yes", database=database, backups=tmp_path)
    with psycopg.connect(database[0]) as conn:
        assert conn.execute("SELECT count(*) FROM universities").fetchone()[0] == 1


def test_a_damaged_dump_fails_the_restore_test(database, tmp_path):
    run("backup.sh", database=database, backups=tmp_path)
    (dump,) = tmp_path.glob("pathly-*.dump")
    dump.write_bytes(dump.read_bytes()[:3000])
    assert run("restore-test.sh", str(dump), database=database, backups=tmp_path, check=False).returncode != 0


def test_a_restore_that_differs_from_the_backup_fails(database, tmp_path):
    run("backup.sh", database=database, backups=tmp_path)
    (dump,) = tmp_path.glob("pathly-*.dump")
    counts = Path(str(dump) + ".counts")
    counts.write_text(counts.read_text().replace("universities|1", "universities|2"))
    result = run("restore-test.sh", database=database, backups=tmp_path, check=False)
    assert result.returncode != 0 and "differ" in result.stderr


def test_no_backup_is_reported_and_old_ones_are_removed(database, tmp_path):
    assert run("check-backup.sh", database=database, backups=tmp_path, check=False).returncode != 0
    old = tmp_path / "pathly-20200101T000000Z.dump"
    old.write_text("x")
    os.utime(old, (1577836800, 1577836800))
    run("backup.sh", database=database, backups=tmp_path)
    assert not old.exists() and len(list(tmp_path.glob("pathly-*.dump"))) == 1


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(503 if self.path == "/health/db" and self.server.db_down else 200)
        self.end_headers()

    def log_message(self, *args):
        pass


def test_the_health_check_reports_every_failing_address():
    if not shutil.which("curl"):
        pytest.skip("curl is not installed")
    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    server.db_down = False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d" % server.server_port
    script = str(ROOT / "deploy" / "monitoring" / "check-health.sh")
    try:
        up = subprocess.run(["bash", script, url], capture_output=True, text=True)
        assert up.returncode == 0 and up.stdout.count(" OK ") == 2
        server.db_down = True
        down = subprocess.run(["bash", script, url], capture_output=True, text=True)
        assert down.returncode == 1 and "FAIL" in down.stderr and "/health/db" in down.stderr
        gone = subprocess.run(["bash", script, "http://127.0.0.1:1"], capture_output=True, text=True, env={**os.environ, "TIMEOUT": "2"})
        assert gone.returncode == 1
        assert subprocess.run(["bash", script], capture_output=True, text=True).returncode == 2
    finally:
        server.shutdown()
