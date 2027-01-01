"""Public programme catalogue (DIP-35): filtered list and one programme with its requirements.

No account is needed: this is the data the public pages show, each record with its status, its
source and its verification date. Every record is returned, whatever its status, so a reader sees
what is Verified and what is not; the status is the one that holds today.
"""

from datetime import date
from typing import List, Literal, Optional

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.db import get_conn
from app.dependencies import get_today
from app.repositories.programmes import ProgrammeCatalogue
from app.schemas.programmes import ProgrammeWithRequirements, ProgrammeList

router = APIRouter(prefix="/programs", tags=["programmes"])


@router.get("", response_model=ProgrammeList, summary="List programmes with filters")
def list_programmes(
    level: Optional[List[Literal["bachelor", "master", "phd"]]] = Query(
        None, description="Degree level. Repeat the parameter for several."
    ),
    country: Optional[List[str]] = Query(
        None, description="Country of the university; ignores case. Repeatable."
    ),
    field: Optional[List[str]] = Query(
        None, description="Field of study; ignores case. Repeatable."
    ),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    today: date = Depends(get_today),
) -> ProgrammeList:
    """Programmes that match all the filters that are given; the values of one filter are
    alternatives. Without filters every programme is listed, ordered by university and name."""
    return ProgrammeCatalogue(conn).search(level, country, field, limit, offset, today)


@router.get(
    "/{programme_id}",
    response_model=ProgrammeWithRequirements,
    summary="One programme with its requirements and deadlines",
    responses={404: {"description": "No programme has this id"}},
)
def get_programme(
    programme_id: int,
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    today: date = Depends(get_today),
) -> ProgrammeWithRequirements:
    """Every requirement and deadline of the programme with its status today, its source (URL,
    title, tier) and its verification date (`verified_at`, valid until `valid_until`)."""
    programme = ProgrammeCatalogue(conn).get(programme_id, today)
    if programme is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Programme not found")
    return programme
