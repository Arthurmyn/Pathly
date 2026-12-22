"""Scheduled job: rebuild the knowledge chunks from Verified records (DIP-44).

    python -m app.jobs.knowledge                  # today
    python -m app.jobs.knowledge --today 2027-01-05
    python -m app.jobs.knowledge --programme 12   # one programme only

Run it after the freshness job. Retrieval does not depend on it for correctness (it checks the live
record), only for what can be found: new Verified records become searchable after a run, and the
chunks of records that stopped being Verified are deleted. Running it twice changes nothing.
"""

import argparse
import logging
import os
import sys
from datetime import date
from typing import List, Optional

import psycopg
from psycopg.rows import dict_row

from app.services.knowledge import sync

log = logging.getLogger("pathly.jobs.knowledge")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--today", type=date.fromisoformat, default=None, help="YYYY-MM-DD")
    parser.add_argument("--programme", type=int, default=None, help="only this programme id")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        log.error("Set DATABASE_URL")
        return 2
    today = args.today or date.today()
    with psycopg.connect(database_url, autocommit=True, row_factory=dict_row) as conn:
        report = sync(conn, today, args.programme)
    log.info(
        "Knowledge chunks on %s: %d created, %d updated, %d unchanged, %d removed",
        today.isoformat(),
        report.created,
        report.updated,
        report.unchanged,
        report.removed,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
