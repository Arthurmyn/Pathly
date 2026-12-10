"""Applications of the signed-in applicant (DIP-39): the eligibility report of one of them."""

from datetime import date
from typing import Optional

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.db import get_conn
from app.dependencies import get_today
from app.repositories.users import User
from app.routers.profile import require_applicant
from app.schemas.eligibility import EligibilityReport
from app.services.eligibility_report import build_report

router = APIRouter(prefix="/applications", tags=["applications"])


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
    conn: psycopg.Connection = Depends(get_conn),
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
