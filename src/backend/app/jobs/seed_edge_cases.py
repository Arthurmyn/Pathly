"""Load the synthetic evaluation edge cases (DIP-57) into an evaluation database.

    python -m app.jobs.seed_edge_cases                 # DATABASE_URL, evaluation/datasets/edge-cases.json
    python -m app.jobs.seed_edge_cases --data FILE

The edge cases are invented records (stale, conflicting, missing, unverified and values on
thresholds) for testing eligibility and the advisor; see docs/evaluation.md, section 9.6. They are
not part of the pilot catalogue: load them into a database used for evaluation, not into the one the
public website reads. The loader refuses a file that is not marked synthetic or that names a URL
outside the reserved `.example` domain, so real-looking data cannot be loaded as an edge case.

Like the pilot seed it runs in one transaction, can be run again (it updates by natural key and
replaces the records of the edge-case programmes) and stops when a record already has history.
"""

# ruff: noqa: E501

import argparse
import json
import logging
import os
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.domain.freshness import snapshot_hash

log = logging.getLogger("pathly.jobs.seed_edge_cases")

# The Docker image has no repository around the app: there the environment names the files.
_PARENTS = Path(__file__).resolve().parents
REPO = _PARENTS[min(4, len(_PARENTS) - 1)]
DEFAULT_FILE = REPO / "evaluation" / "datasets" / "edge-cases.json"
SLUG_PREFIX = "eval-"
SYNTHETIC_MARK = "(synthetic)"


@dataclass
class Report:
    universities: int = 0
    sources: int = 0
    snapshots: int = 0
    programmes: int = 0
    requirements: int = 0
    deadlines: int = 0


def _date(value: Optional[str]) -> Optional[date]:
    return date.fromisoformat(value) if value else None


def check_synthetic(data: Dict[str, Any]) -> None:
    """Raise ValueError unless the file is plainly synthetic."""
    if data.get("synthetic") is not True:
        raise ValueError("The file is not marked synthetic")
    urls = [u["websiteUrl"] for u in data["universities"]]
    urls += [s["url"] for s in data["sources"]] + [p["officialUrl"] for p in data["programmes"]]
    for url in urls:
        host = urlparse(url).hostname or ""
        if not host.endswith(".example"):
            raise ValueError("Not a reserved .example URL: %s" % url)
    for u in data["universities"]:
        if not u["name"].endswith(SYNTHETIC_MARK):
            raise ValueError(
                "A synthetic university name ends in %s: %s" % (SYNTHETIC_MARK, u["name"])
            )
    for p in data["programmes"]:
        if not p["slug"].startswith(SLUG_PREFIX):
            raise ValueError(
                "An edge-case programme slug starts with %s: %s" % (SLUG_PREFIX, p["slug"])
            )


def load(conn: psycopg.Connection, data: Dict[str, Any]) -> Report:
    """Load the edge cases inside the caller's transaction and return what was written."""
    check_synthetic(data)
    report = Report()

    universities: Dict[str, int] = {}
    for u in data["universities"]:
        universities[u["id"]] = conn.execute(
            """INSERT INTO universities (name, country, website_url) VALUES (%s, %s, %s)
               ON CONFLICT (name, country) DO UPDATE SET website_url = EXCLUDED.website_url
               RETURNING id""",
            (u["name"], u["country"], u["websiteUrl"]),
        ).fetchone()["id"]
        report.universities += 1

    sources: Dict[str, int] = {}
    snapshots: Dict[str, Optional[int]] = {}
    for s in data["sources"]:
        sources[s["id"]] = conn.execute(
            """INSERT INTO sources (url, title, tier) VALUES (%s, %s, %s)
               ON CONFLICT (url) DO UPDATE SET title = EXCLUDED.title, tier = EXCLUDED.tier
               RETURNING id""",
            (s["url"], s["title"], s["tier"]),
        ).fetchone()["id"]
        report.sources += 1
        snapshots[s["id"]] = None
        if s.get("snapshot"):
            content = s["snapshot"]["text"].encode("utf-8")
            found = conn.execute(
                "SELECT id FROM source_snapshots WHERE source_id = %s AND content_sha256 = encode(sha256(%s::bytea), 'hex')",
                (sources[s["id"]], content),
            ).fetchone()
            if found:
                snapshots[s["id"]] = found["id"]
            else:
                snapshots[s["id"]] = conn.execute(
                    """INSERT INTO source_snapshots
                           (source_id, retrieved_at, content_type, content, content_sha256, fingerprint)
                       VALUES (%s, %s, 'text/plain', %s, encode(sha256(%s::bytea), 'hex'), %s) RETURNING id""",
                    (
                        sources[s["id"]],
                        s["snapshot"]["retrievedAt"],
                        content,
                        content,
                        snapshot_hash(content),
                    ),
                ).fetchone()["id"]
                report.snapshots += 1

    programmes: Dict[str, int] = {}
    for p in data["programmes"]:
        programmes[p["slug"]] = conn.execute(
            """INSERT INTO programmes (university_id, slug, name, level, field, language, format, official_url)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
               ON CONFLICT (slug) DO UPDATE SET
                   university_id = EXCLUDED.university_id, name = EXCLUDED.name, level = EXCLUDED.level,
                   field = EXCLUDED.field, language = EXCLUDED.language, format = EXCLUDED.format,
                   official_url = EXCLUDED.official_url
               RETURNING id""",
            (
                universities[p["university"]],
                p["slug"],
                p["name"],
                p["level"],
                p["field"],
                p["language"],
                p["format"],
                p["officialUrl"],
            ),
        ).fetchone()["id"]
        report.programmes += 1

    ids = list(programmes.values())
    try:
        with conn.transaction():  # a savepoint, so the message below is the only effect
            conn.execute("DELETE FROM requirements WHERE programme_id = ANY(%s)", (ids,))
            conn.execute("DELETE FROM deadlines WHERE programme_id = ANY(%s)", (ids,))
    except psycopg.errors.ForeignKeyViolation as exc:
        raise SystemExit(
            "An edge-case record already has history (verification log, chunks or eligibility results), so it cannot be replaced: %s"
            % exc
        )

    for r in data["requirements"]:
        conn.execute(
            """INSERT INTO requirements
                   (programme_id, source_id, snapshot_id, kind, label, operator, value, test, section_min,
                    unit, pathway, status, verified_at, valid_until, conflict_note)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (
                programmes[r["programme"]],
                sources[r["source"]],
                snapshots[r["source"]],
                r["kind"],
                r["label"],
                r["operator"],
                None if r["value"] is None else Jsonb(r["value"]),
                r["test"],
                r["sectionMin"],
                r["unit"],
                r["pathway"],
                r["status"],
                _date(r["verifiedAt"]),
                _date(r["validUntil"]),
                r["conflictNote"],
            ),
        )
        report.requirements += 1

    for d in data["deadlines"]:
        conn.execute(
            """INSERT INTO deadlines
                   (programme_id, source_id, kind, label, operator, due_date, pathway, status,
                    verified_at, valid_until, conflict_note)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (
                programmes[d["programme"]],
                sources[d["source"]],
                d["kind"],
                d["label"],
                d["operator"],
                _date(d["dueDate"]),
                d["pathway"],
                d["status"],
                _date(d["verifiedAt"]),
                _date(d["validUntil"]),
                d["conflictNote"],
            ),
        )
        report.deadlines += 1
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--data", type=Path, default=Path(os.environ.get("EDGE_CASES_FILE", DEFAULT_FILE))
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        log.error("Set DATABASE_URL")
        return 2
    data = json.loads(args.data.read_text(encoding="utf-8"))
    try:
        check_synthetic(data)
    except ValueError as error:
        log.error("Refusing to load %s: %s", args.data, error)
        return 2
    with psycopg.connect(database_url, row_factory=dict_row) as conn:
        report = load(conn, data)  # one transaction: all or nothing
    log.info(
        "Loaded synthetic edge cases: %d universities, %d sources, %d page snapshots, %d programmes, %d requirements, %d deadlines",
        report.universities,
        report.sources,
        report.snapshots,
        report.programmes,
        report.requirements,
        report.deadlines,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
