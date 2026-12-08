"""Scheduled job: expire Verified records and flag records whose source page changed (DIP-31).

Run once a day, for example by the `jobs` service in docker-compose.yml or by cron:

    python -m app.jobs.freshness                    # today, and check the sources
    python -m app.jobs.freshness --today 2027-09-01 # as if it were that day
    python -m app.jobs.freshness --skip-sources     # expiry only, no network

1. Expiry. A Verified requirement or deadline whose last valid day (app/domain/freshness.py) is
   before today becomes Stale. Each requirement change is written to verification_log with actor
   'system'; the log has no place for deadlines yet, so those are only reported.
2. Source check. Every source with an archived snapshot (source_snapshots, DIP-32) is downloaded
   and fingerprinted. When the fingerprint differs from its latest snapshot, every record that uses the source and is not Missing
   gets `source_changed_at`; an administrator clears it by reviewing the record. A page that
   cannot be downloaded is reported and changes nothing.

Running the job twice on the same day changes nothing the second time.
"""

import argparse
import logging
import os
import sys
from dataclasses import dataclass, field
from datetime import date
from typing import Callable, List, Optional

import psycopg
from psycopg.rows import dict_row

from app.domain.freshness import (
    deadline_valid_until,
    is_expired,
    requirement_valid_until,
    snapshot_hash,
)
from app.domain.records import DataStatus
from app.domain.verification import check_transition
from app.jobs.fetch import FetchError, fetch_page

log = logging.getLogger("pathly.jobs.freshness")

Fetch = Callable[[str], bytes]


@dataclass
class FreshnessReport:
    stale_requirements: List[int] = field(default_factory=list)
    stale_deadlines: List[int] = field(default_factory=list)
    changed_sources: List[int] = field(default_factory=list)
    unreachable_sources: List[int] = field(default_factory=list)
    flagged_requirements: List[int] = field(default_factory=list)
    flagged_deadlines: List[int] = field(default_factory=list)


def expire_records(conn: psycopg.Connection, today: date, report: FreshnessReport) -> None:
    """Move every Verified record past its last valid day to Stale, in one transaction."""
    # Verified -> Stale is in the transition table; checked here so the job follows the same rules.
    check_transition(DataStatus.VERIFIED, DataStatus.STALE, source_tier=None, has_value=True)
    with conn.transaction(), conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(
            "SELECT id, verified_at, valid_until FROM requirements "
            "WHERE status = 'verified' ORDER BY id FOR UPDATE"
        ).fetchall()
        expired = []
        for row in rows:
            last_day = requirement_valid_until(row["verified_at"], row["valid_until"])
            if is_expired(last_day, today):
                expired.append((row["id"], last_day))
        if expired:
            ids = [rid for rid, _ in expired]
            cur.execute(
                "UPDATE requirements SET status = 'stale' WHERE id = ANY(%s)",
                (ids,),
            )
            cur.executemany(
                "INSERT INTO verification_log "
                "(requirement_id, admin_id, actor, from_status, to_status, note) "
                "VALUES (%s, NULL, 'system', 'verified', 'stale', %s)",
                [(rid, "Validity ended on %s" % day.isoformat()) for rid, day in expired],
            )
            report.stale_requirements.extend(ids)

        rows = cur.execute(
            "SELECT id, due_date, valid_until FROM deadlines "
            "WHERE status = 'verified' ORDER BY id FOR UPDATE"
        ).fetchall()
        ids = [
            row["id"]
            for row in rows
            if is_expired(deadline_valid_until(row["due_date"], row["valid_until"]), today)
        ]
        if ids:
            cur.execute("UPDATE deadlines SET status = 'stale' WHERE id = ANY(%s)", (ids,))
            report.stale_deadlines.extend(ids)


def check_sources(conn: psycopg.Connection, fetch: Fetch, report: FreshnessReport) -> None:
    """Fingerprint each archived source and flag the records of the ones that changed.

    Pages are downloaded outside any transaction; each source is then updated in its own one.
    """
    with conn.cursor(row_factory=dict_row) as cur:
        sources = cur.execute(
            "SELECT DISTINCT ON (s.id) s.id, s.url, ss.fingerprint "
            "FROM sources s JOIN source_snapshots ss ON ss.source_id = s.id "
            "ORDER BY s.id, ss.retrieved_at DESC, ss.id DESC"
        ).fetchall()

    for source in sources:
        try:
            current = snapshot_hash(fetch(source["url"]))
        except FetchError as exc:
            log.warning("Source %s could not be checked: %s", source["id"], exc)
            report.unreachable_sources.append(source["id"])
            continue

        with conn.transaction(), conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                "UPDATE sources SET last_hash = %s, last_checked_at = now() WHERE id = %s",
                (current, source["id"]),
            )
            if current == source["fingerprint"]:
                continue
            report.changed_sources.append(source["id"])
            for table, flagged in (
                ("requirements", report.flagged_requirements),
                ("deadlines", report.flagged_deadlines),
            ):
                rows = cur.execute(
                    "UPDATE " + table + " SET source_changed_at = now() "
                    "WHERE source_id = %s AND status <> 'missing' "
                    "AND source_changed_at IS NULL RETURNING id",
                    (source["id"],),
                ).fetchall()
                flagged.extend(row["id"] for row in rows)


def run(
    conn: psycopg.Connection,
    today: date,
    fetch: Optional[Fetch] = fetch_page,
) -> FreshnessReport:
    """Expire records, then check sources unless `fetch` is None."""
    report = FreshnessReport()
    expire_records(conn, today, report)
    if fetch is not None:
        check_sources(conn, fetch, report)
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--today",
        type=date.fromisoformat,
        default=None,
        help="run as if it were this day (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--skip-sources",
        action="store_true",
        help="only expire records; do not download source pages",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        log.error("Set DATABASE_URL")
        return 2
    today = args.today or date.today()
    with psycopg.connect(database_url, autocommit=True) as conn:
        report = run(conn, today, None if args.skip_sources else fetch_page)
    log.info(
        "Freshness on %s: %d requirements and %d deadlines Stale; %d sources changed, "
        "%d unreachable; %d requirements and %d deadlines flagged",
        today.isoformat(),
        len(report.stale_requirements),
        len(report.stale_deadlines),
        len(report.changed_sources),
        len(report.unreachable_sources),
        len(report.flagged_requirements),
        len(report.flagged_deadlines),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
