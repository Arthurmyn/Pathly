from datetime import date, datetime
from enum import Enum
from typing import Any, List, Optional

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.db import get_conn
from app.dependencies import get_today
from app.domain.records import DataStatus
from app.domain.verification import TransitionError
from app.repositories.users import User, UserRepository
from app.repositories.verification_queue import (
    QUEUE_STATUSES,
    LogEntry,
    QueueItem,
    VerificationQueueRepository,
    counts,
)
from app.routers.auth import require_administrator
from app.services import roadmaps
from app.services.verification import NotAdministrator, RequirementNotFound, VerificationService

# The guard sits on the router, so every route added here is administrator-only by default.
router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_administrator)])


@router.get("/users", response_model=List[User])
def list_users(conn: psycopg.Connection = Depends(get_conn, scope="function")) -> List[User]:
    """All accounts (no password hashes). Administrator only."""
    return UserRepository(conn).list_all()


class QueueStatus(str, Enum):
    """The statuses that have a queue. Verified records are not in one."""

    STALE = "stale"
    MISSING = "missing"
    UNVERIFIED = "unverified"
    CONFLICT = "conflict"


class Queue(BaseModel):
    # How many records wait in each queue on the day, whatever the filter.
    counts: dict
    total: int  # records in the filtered queues, before limit and offset
    items: List[QueueItem]


@router.get("/queue", response_model=Queue)
def verification_queue(
    status_filter: Optional[List[QueueStatus]] = Query(
        None, alias="status", description="Only these queues; repeat the parameter for several."
    ),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    today: date = Depends(get_today),
) -> Queue:
    """Records that cannot be used as facts today: conflict, stale, missing, unverified."""
    items = VerificationQueueRepository(conn).items(today)
    wanted = {DataStatus(s.value) for s in status_filter} if status_filter else set(QUEUE_STATUSES)
    shown = [item for item in items if item.status in wanted]
    return Queue(counts=counts(items), total=len(shown), items=shown[offset : offset + limit])


class StatusChangeRequest(BaseModel):
    status: DataStatus
    note: Optional[str] = Field(None, max_length=2000)
    # Only for Unverified: the value entered from the source. Leave it out to keep the stored one.
    value: Any = None
    # Only for Verified: the last valid day. Default: 180 days from today.
    valid_until: Optional[date] = None


class StatusChangeResult(BaseModel):
    log_id: int
    requirement_id: int
    admin_id: int
    from_status: DataStatus
    to_status: DataStatus
    note: Optional[str] = None
    at: datetime
    verified_at: Optional[date] = None
    valid_until: Optional[date] = None


@router.patch("/requirements/{requirement_id}/status", response_model=StatusChangeResult)
def change_requirement_status(
    requirement_id: int,
    body: StatusChangeRequest,
    admin: User = Depends(require_administrator),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    today: date = Depends(get_today),
) -> StatusChangeResult:
    """Move a requirement to a new status; the change is written to the verification log.

    404 if the requirement does not exist; 409 if the status change is not allowed from the
    current status or breaks a rule (Tier 1 source, value, conflict note, dates). Nothing is
    written when a change is refused.
    """
    arguments = {"note": body.note, "valid_until": body.valid_until, "today": today}
    if "value" in body.model_fields_set:
        arguments["value"] = body.value
    try:
        change = VerificationService(conn).change_status(
            requirement_id, body.status, admin.id, **arguments
        )
    except RequirementNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Requirement not found") from None
    except TransitionError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None
    except NotAdministrator:  # the account lost its role between the guard and the change
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your role cannot do this") from None
    roadmaps.recompute_for_requirement(conn, requirement_id, today)
    dates = conn.execute(
        "SELECT verified_at, valid_until FROM requirements WHERE id = %s", (requirement_id,)
    ).fetchone()
    return StatusChangeResult(**vars(change), **dates)


@router.get("/requirements/{requirement_id}/log", response_model=List[LogEntry])
def requirement_log(
    requirement_id: int, conn: psycopg.Connection = Depends(get_conn, scope="function")
) -> List[LogEntry]:
    """Every logged status change of one requirement, oldest first."""
    repository = VerificationQueueRepository(conn)
    if not repository.requirement_exists(requirement_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Requirement not found")
    return repository.history(requirement_id)
