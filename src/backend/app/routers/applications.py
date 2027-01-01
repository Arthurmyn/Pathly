"""Applications of the signed-in applicant: the shortlist, status changes and the checklist
(DIP-42), and the eligibility report of one application (DIP-39).

All routes are for applicants only, and each works on the applicant's own applications:
another applicant's application is a 404, never a 403.
"""

from datetime import date
from typing import List, Optional

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.db import get_conn
from app.dependencies import get_today
from app.domain.applications import TransitionError
from app.repositories.users import User
from app.routers.profile import require_applicant
from app.schemas.applications import (
    ApplicationCreate,
    ApplicationOut,
    ApplicationStatus,
    ChecklistItemOut,
    ChecklistOut,
    ChecklistTick,
    StatusChange,
)
from app.schemas.eligibility import EligibilityReport
from app.services import applications as service
from app.services.eligibility_report import build_report

router = APIRouter(prefix="/applications", tags=["applications"])

_NOT_FOUND = {404: {"description": "The applicant has no application with this id"}}


def _not_found(error: service.NotFound) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, str(error))


@router.post(
    "",
    response_model=ApplicationOut,
    status_code=status.HTTP_201_CREATED,
    summary="Add a programme to the shortlist",
    responses={
        404: {"description": "No programme with this id"},
        409: {"description": "The programme is already in the shortlist"},
    },
)
def create_application(
    body: ApplicationCreate,
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    today: date = Depends(get_today),
) -> ApplicationOut:
    """The new application starts as `shortlisted`. Its eligibility results are computed at once;
    its roadmap is built when it is first read. A programme can be shortlisted once: a second
    request is a 409 that names the existing application in `application_id`."""
    try:
        return service.create(conn, user.id, body.programme_id, today)
    except service.NotFound as error:
        raise _not_found(error) from None
    except service.AlreadyShortlisted as error:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {"message": str(error), "application_id": error.application_id},
        ) from None


@router.get("", response_model=List[ApplicationOut], summary="The applicant's applications")
def list_applications(
    status_filter: Optional[List[ApplicationStatus]] = Query(
        None, alias="status", description="Keep only these statuses (repeat the parameter)"
    ),
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
) -> List[ApplicationOut]:
    """Newest first, each with its programme and the statuses it may change to. With
    `?status=shortlisted` this is the shortlist."""
    return service.list_for(conn, user.id, status_filter)


@router.get(
    "/{application_id}",
    response_model=ApplicationOut,
    summary="One application",
    responses=_NOT_FOUND,
)
def get_application(
    application_id: int,
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
) -> ApplicationOut:
    try:
        return service.get(conn, user.id, application_id)
    except service.NotFound as error:
        raise _not_found(error) from None


@router.patch(
    "/{application_id}",
    response_model=ApplicationOut,
    summary="Change the status of an application",
    responses={
        **_NOT_FOUND,
        409: {"description": "The status cannot change this way (see next_statuses)"},
    },
)
def change_status(
    application_id: int,
    body: StatusChange,
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
) -> ApplicationOut:
    """Allowed changes: shortlisted -> preparing -> submitted -> accepted -> enrolled, submitted
    -> rejected, any open status -> withdrawn, and withdrawn or rejected -> shortlisted. Pathly
    does not submit applications: these are the steps the applicant reports. Asking for the
    current status changes nothing."""
    try:
        return service.change_status(conn, user.id, application_id, body.status)
    except service.NotFound as error:
        raise _not_found(error) from None
    except TransitionError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None


@router.delete(
    "/{application_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Remove a programme from the shortlist",
    responses=_NOT_FOUND,
)
def delete_application(
    application_id: int,
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
) -> Response:
    """Deletes the application with its eligibility results, roadmap and checklist ticks."""
    try:
        service.delete(conn, user.id, application_id)
    except service.NotFound as error:
        raise _not_found(error) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{application_id}/checklist",
    response_model=ChecklistOut,
    summary="Checklist of the programme's requirements and documents",
    responses=_NOT_FOUND,
)
def get_checklist(
    application_id: int,
    pathway: Optional[str] = Query(None, description="Only the requirements of this pathway"),
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    today: date = Depends(get_today),
) -> ChecklistOut:
    """Built from the programme's requirements on every read, so it follows them: one item per
    requirement, the programme's document requirements, then the standard documents. An item
    whose record is not Verified today has `to_verify` true. `done` is the applicant's tick."""
    try:
        return service.checklist(conn, user.id, application_id, today, pathway)
    except service.NotFound as error:
        raise _not_found(error) from None


@router.put(
    "/{application_id}/checklist/{item_key}",
    response_model=ChecklistItemOut,
    summary="Tick or untick a checklist item",
    responses={404: {"description": "No such application, or no such item on its checklist"}},
)
def tick_item(
    application_id: int,
    item_key: str,
    body: ChecklistTick,
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    today: date = Depends(get_today),
) -> ChecklistItemOut:
    """Setting the same value twice is harmless. Only keys on the current checklist are taken."""
    try:
        return service.tick(conn, user.id, application_id, item_key, body.done, today)
    except service.NotFound as error:
        raise _not_found(error) from None


@router.get(
    "/{application_id}/eligibility",
    response_model=EligibilityReport,
    summary="Eligibility of the applicant for the programme of an application",
    responses={404: {"description": "The applicant has no application with this id"}},
)
def get_eligibility(
    application_id: int,
    pathway: Optional[str] = Query(None, description="Only the requirements of this pathway"),
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    today: date = Depends(get_today),
) -> EligibilityReport:
    """One result per requirement, each with its outcome, the rule, the applicant's value, the
    source and the verification date, and a summary with the counts and the gaps grouped by
    reason. Outcomes are `met`, `not_met`, `pending` and `unknown`; a requirement whose record is
    not verified today, or whose profile value is missing, is `unknown`, never `met`. The report
    is computed now from the stored profile; another applicant's application is a 404."""
    report = build_report(conn, user.id, application_id, today, pathway)
    if report is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    return report
