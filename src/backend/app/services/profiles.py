"""Saving the applicant's profile (DIP-36), shared by PUT /profile and the onboarding
confirmation (DIP-45): the profile is replaced and everything computed from it is recomputed in
the same transaction."""

from datetime import date

import psycopg

from app.repositories.profiles import ProfileRepository, to_domain
from app.schemas.profile import ProfileIn, ProfileOut
from app.services import roadmaps
from app.services.eligibility import recompute_for_user


def save_and_recompute(
    conn: psycopg.Connection, user_id: int, profile: ProfileIn, today: date
) -> ProfileOut:
    with conn.transaction():
        saved = ProfileRepository(conn).save(user_id, profile)
        recompute_for_user(conn, user_id, to_domain(profile), today)
        roadmaps.recompute_for_user(conn, user_id, today)
    return saved
