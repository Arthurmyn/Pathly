"""Verification service: an administrator changes the status of a requirement (FR-07).

Each change checks the transition rules in app/domain/verification.py, updates the requirement
and writes one row to `verification_log` with the administrator and the time, all in one
transaction. The requirement row is locked first, so two administrators changing the same record
at once are applied one after the other, each from the status the other one left.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Optional

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.domain.records import DataStatus
from app.domain.verification import DEFAULT_VALIDITY_DAYS, TransitionError, check_transition

# Marks "keep the stored value"; None would mean "no value".
_KEEP: Any = object()


class NotAdministrator(PermissionError):
    """The acting user does not exist or is not an administrator."""


class RequirementNotFound(LookupError):
    """No requirement has the given id."""


@dataclass(frozen=True)
class StatusChange:
    """One row written to verification_log."""

    log_id: int
    requirement_id: int
    admin_id: int
    from_status: DataStatus
    to_status: DataStatus
    note: Optional[str]
    at: datetime


class VerificationService:
    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def change_status(
        self,
        requirement_id: int,
        target: DataStatus,
        admin_id: int,
        note: Optional[str] = None,
        value: Any = _KEEP,
        valid_until: Optional[date] = None,
        today: Optional[date] = None,
    ) -> StatusChange:
        """Move the requirement to `target` and log it. Raises TransitionError if not allowed.

        - Verified: `verified_at` becomes today; `valid_until` is the given date or today plus
          DEFAULT_VALIDITY_DAYS.
        - Unverified: `value` may replace the stored value (required when leaving Missing);
          the verification dates are cleared.
        - Conflict: `note` is required and is stored as the conflict note.
        - Missing: the value and the verification dates are cleared.
        Every change clears the record's `source_changed_at` flag (the administrator reviewed
        it). Verifying links the record to the latest snapshot of its source (see `_snapshot`).
        """
        target = DataStatus(target)
        today = today or date.today()
        note = note.strip() if note and note.strip() else None
        if value is not _KEEP and target is not DataStatus.UNVERIFIED:
            raise TransitionError("A new value can only be entered as Unverified")
        if valid_until is not None and target is not DataStatus.VERIFIED:
            raise TransitionError("A validity date can only be given when verifying")

        with self._conn.transaction(), self._conn.cursor(row_factory=dict_row) as cur:
            self._require_administrator(cur, admin_id)
            record = cur.execute(
                "SELECT r.status, r.value, r.verified_at, r.valid_until, r.source_id, "
                "r.snapshot_id, s.tier, s.last_hash, s.last_checked_at "
                "FROM requirements r JOIN sources s ON s.id = r.source_id "
                "WHERE r.id = %s FOR UPDATE OF r",
                (requirement_id,),
            ).fetchone()
            if record is None:
                raise RequirementNotFound("Requirement %s does not exist" % requirement_id)

            current = DataStatus(record["status"])
            new_value = record["value"] if value is _KEEP else value
            if target is DataStatus.MISSING:
                new_value = None
            check_transition(current, target, record["tier"], new_value is not None, note)

            verified_at, until = self._dates(target, record, valid_until, today)
            snapshot_id = self._snapshot(cur, target, record)
            cur.execute(
                "UPDATE requirements SET status = %s, value = %s, verified_at = %s, "
                "valid_until = %s, conflict_note = %s, snapshot_id = %s, "
                "source_changed_at = NULL WHERE id = %s",
                (
                    target.value,
                    None if new_value is None else Jsonb(new_value),
                    verified_at,
                    until,
                    note if target is DataStatus.CONFLICT else None,
                    snapshot_id,
                    requirement_id,
                ),
            )
            row = cur.execute(
                "INSERT INTO verification_log "
                "(requirement_id, admin_id, from_status, to_status, note) "
                "VALUES (%s, %s, %s, %s, %s) RETURNING id, at",
                (requirement_id, admin_id, current.value, target.value, note),
            ).fetchone()

        return StatusChange(
            log_id=row["id"],
            requirement_id=requirement_id,
            admin_id=admin_id,
            from_status=current,
            to_status=target,
            note=note,
            at=row["at"],
        )

    @staticmethod
    def _snapshot(cur: psycopg.Cursor, target: DataStatus, record: dict) -> Optional[int]:
        """The snapshot the record points to after the change (DIP-32).

        Verified uses the latest snapshot of the record's source, which must exist and must not
        be older than a change the daily job has seen (a check at the same time counts as
        newer). Unverified and Missing drop the link; Stale and Conflict keep the snapshot of
        the last verification.
        """
        if target in (DataStatus.UNVERIFIED, DataStatus.MISSING):
            return None
        if target is not DataStatus.VERIFIED:
            return record["snapshot_id"]
        latest = cur.execute(
            "SELECT id, fingerprint, retrieved_at FROM source_snapshots WHERE source_id = %s "
            "ORDER BY retrieved_at DESC, id DESC LIMIT 1",
            (record["source_id"],),
        ).fetchone()
        if latest is None:
            raise TransitionError("Archive the source page before verifying the record")
        if (
            record["last_checked_at"] is not None
            and record["last_checked_at"] >= latest["retrieved_at"]
            and record["last_hash"] != latest["fingerprint"]
        ):
            raise TransitionError(
                "The source page changed after its latest snapshot; archive it again first"
            )
        return latest["id"]

    @staticmethod
    def _require_administrator(cur: psycopg.Cursor, admin_id: int) -> None:
        user = cur.execute("SELECT role FROM users WHERE id = %s", (admin_id,)).fetchone()
        if user is None or user["role"] != "administrator":
            raise NotAdministrator("Only an administrator can change a verification status")

    @staticmethod
    def _dates(target: DataStatus, record: dict, valid_until: Optional[date], today: date):
        """verified_at and valid_until after the change."""
        if target is DataStatus.VERIFIED:
            until = valid_until or today + timedelta(days=DEFAULT_VALIDITY_DAYS)
            if until < today:
                raise TransitionError("The validity date must not be in the past")
            return today, until
        if target in (DataStatus.UNVERIFIED, DataStatus.MISSING):
            return None, None
        # Stale and Conflict keep the dates of the last verification.
        return record["verified_at"], record["valid_until"]
