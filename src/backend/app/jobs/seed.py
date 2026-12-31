"""Seed script: load the pilot dataset into a clean database (DIP-56).

    python -m app.jobs.seed                      # DATABASE_URL, data from the repository
    python -m app.jobs.seed --data DIR --snapshots DIR

Loads universities, sources (with the archived page of each as a snapshot), programmes, requirements and
deadlines of the 20 pilot programmes from `src/frontend/lib/data/catalogue.json`, the file the website
also reads, so the database and the website show the same records. The migrations must have run.
Running it again gives the same rows (it updates by natural key and replaces the requirements and
deadlines of the pilot programmes); it stops with a message when a requirement already has history
(verification log, chunks, eligibility results) that the replacement would break.

What the schema cannot hold is listed in docs/dataset.md: the quote and note of a record, fees, tuition
and document lists (facts), and a Conflict whose value is unknown (stored as Missing with the note).
"""

# ruff: noqa: E501

import argparse
import gzip
import json
import logging
import os
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.domain.freshness import snapshot_hash

log = logging.getLogger("pathly.jobs.seed")

# The Docker image has no repository around the app: there the environment names the files.
_PARENTS = Path(__file__).resolve().parents
REPO = _PARENTS[min(4, len(_PARENTS) - 1)]
DEFAULT_DATA = REPO / "src" / "frontend" / "lib" / "data"
DEFAULT_SNAPSHOTS = REPO / "docs" / "snapshots"

OPERATOR = {
    "degree_required": "in",
    "gpa_min": "gte",
    "language_min": "gte",
    "exam_required": "eq",
    "work_experience_min": "gte",
    "documents_ready": "eq",
}
FORMAT = {"On campus": "on_campus", "Online": "online", "Hybrid": "hybrid"}


@dataclass
class Report:
    universities: int = 0
    sources: int = 0
    snapshots: int = 0
    programmes: int = 0
    requirements: int = 0
    deadlines: int = 0
    stored_as_missing: int = 0


def _date(value: Optional[str]) -> Optional[date]:
    return date.fromisoformat(value) if value else None


def _status(status: str, has_value: bool) -> str:
    """The schema allows Missing exactly when there is no value."""
    return "missing" if not has_value else status


def _source(
    conn, src: Dict[str, Any], snapshots_dir: Path, report: Report, cache: Dict
) -> Tuple[int, Optional[int]]:
    """Insert a source and its archived page once; return (source_id, snapshot_id or None)."""
    if src["url"] in cache:
        return cache[src["url"]]
    source_id = conn.execute(
        """INSERT INTO sources (url, title, tier) VALUES (%s, %s, %s)
           ON CONFLICT (url) DO UPDATE SET title = EXCLUDED.title, tier = EXCLUDED.tier
           RETURNING id""",
        (src["url"], src["title"], src["tier"]),
    ).fetchone()["id"]
    report.sources += 1
    snapshot_id = None
    if src.get("snapshot"):
        path = snapshots_dir / Path(src["snapshot"]).relative_to("docs/snapshots")
        content = gzip.decompress(path.read_bytes())
        found = conn.execute(
            "SELECT id FROM source_snapshots WHERE source_id = %s AND content_sha256 = encode(sha256(%s::bytea), 'hex')",
            (source_id, content),
        ).fetchone()
        if found:
            snapshot_id = found["id"]
        else:
            snapshot_id = conn.execute(
                """INSERT INTO source_snapshots
                       (source_id, retrieved_at, content_type, content, content_sha256, fingerprint)
                   VALUES (%s, %s, 'text/html', %s, encode(sha256(%s::bytea), 'hex'), %s) RETURNING id""",
                (source_id, src["retrievedAt"], content, content, snapshot_hash(content)),
            ).fetchone()["id"]
            report.snapshots += 1
    cache[src["url"]] = (source_id, snapshot_id)
    return cache[src["url"]]


def load(conn, catalogue: Dict[str, Any], snapshots_dir: Path) -> Report:
    """Load the catalogue inside the caller's transaction and return what was written."""
    report = Report()
    cache: Dict = {}
    university_ids: Dict[str, int] = {}
    for u in catalogue["universities"]:
        university_ids[u["id"]] = conn.execute(
            """INSERT INTO universities (name, country, website_url) VALUES (%s, %s, %s)
               ON CONFLICT (name, country) DO UPDATE SET website_url = EXCLUDED.website_url
               RETURNING id""",
            (u["name"], u["country"], u.get("websiteUrl")),
        ).fetchone()["id"]
        report.universities += 1

    programme_ids: Dict[str, int] = {}
    for p in catalogue["programs"]:
        programme_ids[p["slug"]] = conn.execute(
            """INSERT INTO programmes (university_id, slug, name, level, field, language, format, official_url)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
               ON CONFLICT (slug) DO UPDATE SET
                   university_id = EXCLUDED.university_id, name = EXCLUDED.name, level = EXCLUDED.level,
                   field = EXCLUDED.field, language = EXCLUDED.language, format = EXCLUDED.format,
                   official_url = EXCLUDED.official_url
               RETURNING id""",
            (
                university_ids[p["universityId"]],
                p["slug"],
                p["name"],
                p["level"],
                p["field"],
                p["language"],
                FORMAT[p["format"]],
                p["officialUrl"],
            ),
        ).fetchone()["id"]
        report.programmes += 1

    try:
        conn.execute(
            "DELETE FROM requirements WHERE programme_id = ANY(%s)", (list(programme_ids.values()),)
        )
        conn.execute(
            "DELETE FROM deadlines WHERE programme_id = ANY(%s)", (list(programme_ids.values()),)
        )
    except psycopg.errors.ForeignKeyViolation as exc:
        raise SystemExit(
            "A pilot requirement already has history (verification log or chunks), so it cannot be replaced: %s"
            % exc
        )

    for r in catalogue["requirements"]:
        source_id, snapshot_id = _source(conn, r["source"], snapshots_dir, report, cache)
        status = _status(r["status"], r["value"] is not None)
        if status == "verified" and snapshot_id is None:
            status = "unverified"  # Verified needs an archived page
        if status != r["status"]:
            report.stored_as_missing += status == "missing"
        conn.execute(
            """INSERT INTO requirements
                   (programme_id, source_id, snapshot_id, kind, label, operator, value, test, unit, pathway,
                    status, verified_at, valid_until, conflict_note)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (
                programme_ids[r["programSlug"]],
                source_id,
                snapshot_id,
                r["kind"],
                r["label"],
                OPERATOR[r["kind"]],
                None if r["value"] is None else Jsonb(r["value"]),
                r.get("test"),
                r.get("unit"),
                r["pathway"],
                status,
                _date(r.get("verifiedAt")),
                _date(r.get("validUntil")),
                r.get("conflictNote"),
            ),
        )
        report.requirements += 1

    for p in catalogue["programs"]:
        d = p["deadline"]
        source_id, _ = _source(conn, d["source"], snapshots_dir, report, cache)
        status = _status(d["status"], d["date"] is not None)
        if status != d["status"]:
            report.stored_as_missing += status == "missing"
        conn.execute(
            """INSERT INTO deadlines
                   (programme_id, source_id, kind, label, operator, due_date, pathway, status,
                    verified_at, valid_until, conflict_note)
               VALUES (%s, %s, 'application', %s, 'lte', %s, 'Standard', %s, %s, %s, %s)""",
            (
                programme_ids[p["slug"]],
                source_id,
                d["label"],
                _date(d["date"]),
                status,
                _date(d.get("verifiedAt")),
                _date(d.get("validUntil")),
                d.get("conflictNote"),
            ),
        )
        report.deadlines += 1
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--data", type=Path, default=Path(os.environ.get("SEED_DATA_DIR", DEFAULT_DATA))
    )
    parser.add_argument(
        "--snapshots",
        type=Path,
        default=Path(os.environ.get("SEED_SNAPSHOT_DIR", DEFAULT_SNAPSHOTS)),
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        log.error("Set DATABASE_URL")
        return 2
    catalogue = json.loads((args.data / "catalogue.json").read_text(encoding="utf-8"))
    with psycopg.connect(database_url, row_factory=dict_row) as conn:
        report = load(conn, catalogue, args.snapshots)  # one transaction: all or nothing
    log.info(
        "Seeded %d universities, %d sources, %d page snapshots, %d programmes, %d requirements, %d deadlines "
        "(%d stored as Missing because the schema needs a value for any other status)",
        report.universities,
        report.sources,
        report.snapshots,
        report.programmes,
        report.requirements,
        report.deadlines,
        report.stored_as_missing,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
