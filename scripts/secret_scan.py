"""Scan the files tracked by git for secrets that look real (DIP-72).

Usage:  python3 scripts/secret_scan.py          scan the repository, exit 1 on a finding
        python3 scripts/secret_scan.py PATH...  scan these files or folders

It looks for private keys, cloud and API keys, tokens, signed JWTs and database URLs that carry a
password that is not an obvious placeholder. A line that holds a deliberate fake (a test value) can
end with `pragma: allowlist secret`. The scan reads text only and prints the file, the line and
the kind of secret, never the secret itself.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Passwords that mean "fill this in": they are placeholders, not secrets.
PLACEHOLDERS = {
    "change-me",
    "changeme",
    "password",
    "pass",
    "secret",
    "user",
    "example",
    "ci-only",
    "e2e-only",
    "postgres",
    "pathly",
    "your-password",
    "unused",
}

RULES = [
    ("private key", re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----")),
    ("AWS access key id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("Anthropic or OpenAI style API key", re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_-]{20,}")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("signed JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
]
DATABASE_URL = re.compile(r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^:/\s@]+:([^@\s/]+)@")
SKIP_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".svg", ".woff", ".woff2", ".zip"}
SKIP_NAMES = {"package-lock.json"}
ALLOW = "pragma: allowlist secret"
# The values of fakes in tests: a key that says so in its own text.
FAKE_MARKERS = ("not-real", "not-a-real", "example", "dummy", "fake", "placeholder")


def _is_placeholder(password: str) -> bool:
    p = password.strip("\"'").lower()
    return (
        p in PLACEHOLDERS
        or p.startswith(("$", "{", "<", "your-", "change-me"))
        or "${" in p
        or p.isupper()  # PASSWORD, USER, DBNAME
    )


def scan_text(text: str, name: str = "") -> list:
    """Return (line number, kind) for every finding in the text."""
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        if ALLOW in line:
            continue
        for kind, rule in RULES:
            match = rule.search(line)
            if match and not any(m in match.group(0).lower() for m in FAKE_MARKERS):
                found.append((number, kind))
        for match in DATABASE_URL.finditer(line):
            if not _is_placeholder(match.group(1)):
                found.append((number, "database URL with a password"))
    return found


def tracked_files() -> list:
    out = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True
    ).stdout.decode("utf-8", "replace")
    return [ROOT / name for name in out.split("\0") if name]


def scan_paths(paths) -> list:
    """Return (path, line number, kind) for every finding in the given files."""
    findings = []
    for path in paths:
        if path.is_dir():
            findings += scan_paths(sorted(p for p in path.rglob("*") if p.is_file()))
            continue
        if path.suffix.lower() in SKIP_SUFFIXES or path.name in SKIP_NAMES or not path.is_file():
            continue
        try:
            text = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue  # binary
        findings += [(path, number, kind) for number, kind in scan_text(text, path.name)]
    return findings


def main(argv) -> int:
    paths = [Path(a).resolve() for a in argv] or tracked_files()
    findings = scan_paths(paths)
    for path, number, kind in findings:
        try:
            shown = path.relative_to(ROOT)
        except ValueError:
            shown = path
        print("%s:%d: %s" % (shown, number, kind))
    print("%d file(s) scanned, %d finding(s)" % (len(paths), len(findings)))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
