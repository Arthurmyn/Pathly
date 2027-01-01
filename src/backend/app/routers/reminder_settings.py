"""E-mail reminder settings of the signed-in applicant (DIP-65): GET and PUT /reminder-settings.

The daily reminder job (app/jobs/reminders.py) reads them: a switched-off applicant gets no
e-mail, and the intervals are the applicant's own.
"""

import os

import psycopg
from fastapi import APIRouter, Depends

from app.db import get_conn
from app.domain.reminders import parse_offsets
from app.repositories.users import User
from app.routers.profile import require_applicant
from app.schemas.reminder_settings import ReminderSettingsIn, ReminderSettingsOut

router = APIRouter(prefix="/reminder-settings", tags=["reminder-settings"])

DEFAULT_OFFSETS = "7,3,1"


def default_offsets() -> list:
    text = os.environ.get("REMINDER_OFFSETS_DAYS", DEFAULT_OFFSETS)
    return sorted(parse_offsets(text), reverse=True)


@router.get("", response_model=ReminderSettingsOut, summary="The applicant's reminder settings")
def get_settings(
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
) -> ReminderSettingsOut:
    """The saved settings, or the defaults (`saved` false): on, with the job's intervals."""
    row = conn.execute(
        "SELECT email_enabled, offsets_days, updated_at FROM reminder_settings WHERE user_id = %s",
        (user.id,),
    ).fetchone()
    if row is None:
        return ReminderSettingsOut(email_enabled=True, offsets_days=default_offsets(), saved=False)
    return ReminderSettingsOut(
        email_enabled=row["email_enabled"],
        offsets_days=sorted(row["offsets_days"], reverse=True),
        saved=True,
        updated_at=row["updated_at"],
    )


@router.put("", response_model=ReminderSettingsOut, summary="Save the reminder settings")
def put_settings(
    body: ReminderSettingsIn,
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
) -> ReminderSettingsOut:
    """Replaces the settings. Intervals are de-duplicated and sorted, largest first."""
    row = conn.execute(
        "INSERT INTO reminder_settings (user_id, email_enabled, offsets_days) VALUES (%s, %s, %s) "
        "ON CONFLICT (user_id) DO UPDATE SET email_enabled = EXCLUDED.email_enabled, "
        "offsets_days = EXCLUDED.offsets_days, updated_at = now() "
        "RETURNING email_enabled, offsets_days, updated_at",
        (user.id, body.email_enabled, body.offsets_days),
    ).fetchone()
    return ReminderSettingsOut(
        email_enabled=row["email_enabled"],
        offsets_days=sorted(row["offsets_days"], reverse=True),
        saved=True,
        updated_at=row["updated_at"],
    )
