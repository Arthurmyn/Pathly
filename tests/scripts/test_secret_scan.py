"""The repository secret scan (DIP-72): it finds what looks real and the repository is clean."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("secret_scan", ROOT / "scripts/secret_scan.py")
scan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scan)


def kinds(text):
    return [kind for _, kind in scan.scan_text(text)]


def test_the_repository_has_no_secret():
    assert scan.scan_paths(scan.tracked_files()) == []


def test_finds_private_keys_and_provider_keys():
    assert kinds("-----BEGIN RSA " + "PRIVATE KEY-----") == ["private key"]
    assert kinds("key = 'AKIA" + "ABCDEFGHIJKLMNOP'") == ["AWS access key id"]
    assert kinds("k = 'sk-ant-" + "a1b2c3d4e5f6g7h8i9j0k1l2'") == ["Anthropic or OpenAI style API key"]
    assert kinds("t = 'ghp_" + "a" * 36 + "'") == ["GitHub token"]
    assert kinds("t = 'xoxb-" + "1234567890-abcdef'") == ["Slack token"]


def test_finds_a_signed_jwt():
    jwt = ".".join(["eyJhbGciOiJIUzI1NiJ9", "eyJzdWIiOiIxIn0", "c2lnbmF0dXJlLXZhbHVl"])
    assert kinds("Authorization: Bearer " + jwt) == ["signed JWT"]


def test_finds_a_database_url_with_a_real_looking_password():
    assert kinds("DATABASE_URL=postgresql://app:" + "s3cr3tValue9@db.internal/app") == [
        "database URL with a password"
    ]


def test_placeholders_and_marked_fakes_pass():
    assert kinds("DATABASE_URL=postgresql://pathly:change-me@localhost:5432/pathly") == []
    assert kinds("export DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/DBNAME") == []
    assert kinds("url: postgres://${POSTGRES_USER}:${POSTGRES_PASSWORD}@db:5432/x") == []
    assert kinds("api_key='sk-ant-test-not-real'") == []
    assert kinds("k = 'AKIA" + "ABCDEFGHIJKLMNOP'  # pragma: allowlist secret") == []


def test_the_command_line_exits_with_1_on_a_finding_and_0_when_clean(tmp_path):
    bad = tmp_path / "bad.env"
    bad.write_text("TOKEN=ghp_" + "b" * 36 + "\n")
    good = tmp_path / "good.env"
    good.write_text("JWT_SECRET=change-me\n")
    assert scan.main([str(bad)]) == 1
    assert scan.main([str(good)]) == 0
