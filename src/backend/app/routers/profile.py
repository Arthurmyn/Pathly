"""Applicant profile (DIP-36): GET and PUT /profile for the signed-in applicant.

PUT validates every value at the boundary (422 for a value out of range or on an unknown scale),
replaces the profile and recomputes the eligibility results and the roadmaps of all the
applicant's applications in the same transaction, so stored results always follow the profile.
"""

from datetime import date

import psycopg
from fastapi import APIRouter, Depends

from app.db import get_conn
from app.dependencies import get_today
from app.repositories.profiles import ProfileRepository, to_domain
from app.repositories.users import User
from app.routers.auth import require_roles
from app.schemas.profile import ProfileIn, ProfileOut
from app.services import roadmaps
from app.services.eligibility import recompute_for_user

router = APIRouter(prefix="/profile", tags=["profile"])
require_applicant = require_roles("applicant")


@router.get("", response_model=ProfileOut, summary="The applicant's profile")
def get_profile(
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn),
) -> ProfileOut:
    """The stored profile, or an empty one (`updated_at` null) if nothing is saved yet."""
    return ProfileRepository(conn).get(user.id) or ProfileOut()


@router.put(
    "",
    response_model=ProfileOut,
    summary="Replace the applicant's profile",
    responses={422: {"description": "A value is out of range, on an unknown scale or unknown"}},
)
def put_profile(
    profile: ProfileIn,
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn),
    today: date = Depends(get_today),
) -> ProfileOut:
    """Save the whole profile (fields left out become empty) and recompute eligibility."""
    with conn.transaction():
        saved = ProfileRepository(conn).save(user.id, profile)
        recompute_for_user(conn, user.id, to_domain(profile), today)
        roadmaps.recompute_for_user(conn, user.id, today)
    return saved
