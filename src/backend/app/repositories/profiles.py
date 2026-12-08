"""Plain SQL access to `applicant_profiles` (DIP-36), one row per user."""

from typing import Optional

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.domain.eligibility import Exam, LanguageResult, Profile
from app.schemas.profile import ProfileIn, ProfileOut, language_json

_COLUMNS = (
    "current_degree, target_level, field, target_countries, gpa, gpa_scale, language_tests, "
    "exams, work_years, work_field, funding, documents_ready, intake, budget_usd, updated_at"
)


def _float(value) -> Optional[float]:
    return None if value is None else float(value)


def _out(row: dict) -> ProfileOut:
    gpa = None
    if row["gpa"] is not None:
        gpa = {"value": float(row["gpa"]), "scale": float(row["gpa_scale"])}
    language = [
        {"test": test, **{k: v for k, v in entry.items() if v is not None}}
        for test, entry in sorted(row["language_tests"].items())
    ]
    return ProfileOut(
        current_degree=row["current_degree"],
        target_level=row["target_level"],
        field=row["field"],
        target_countries=list(row["target_countries"]),
        gpa=gpa,
        language_tests=language,
        exams=row["exams"],
        work_years=_float(row["work_years"]),
        work_field=row["work_field"],
        funding=row["funding"],
        documents_ready=row["documents_ready"],
        intake=row["intake"],
        budget_usd=row["budget_usd"],
        updated_at=row["updated_at"],
    )


def to_domain(profile: ProfileIn) -> Profile:
    """The parts of the profile the eligibility rules read."""
    return Profile(
        current_degree=profile.current_degree,
        gpa=profile.gpa.value if profile.gpa else None,
        gpa_scale=profile.gpa.scale if profile.gpa else None,
        language={
            t.test: LanguageResult(
                score=t.score,
                planned=t.planned,
                sections=t.sections.model_dump() if t.sections else {},
            )
            for t in profile.language_tests
        },
        exams=[Exam(e.name, e.state) for e in profile.exams],
        work_years=profile.work_years,
        work_field=profile.work_field,
        documents_ready=profile.documents_ready,
    )


class ProfileRepository:
    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def get(self, user_id: int) -> Optional[ProfileOut]:
        with self._conn.cursor(row_factory=dict_row) as cur:
            row = cur.execute(
                "SELECT " + _COLUMNS + " FROM applicant_profiles WHERE user_id = %s", (user_id,)
            ).fetchone()
        return _out(row) if row else None

    def save(self, user_id: int, profile: ProfileIn) -> ProfileOut:
        """Insert or replace the user's profile."""
        values = (
            user_id,
            profile.current_degree,
            profile.target_level,
            profile.field,
            profile.target_countries,
            profile.gpa.value if profile.gpa else None,
            profile.gpa.scale if profile.gpa else None,
            Jsonb(language_json(profile.language_tests)),
            Jsonb([e.model_dump() for e in profile.exams]),
            profile.work_years,
            profile.work_field,
            profile.funding,
            profile.documents_ready,
            profile.intake,
            profile.budget_usd,
        )
        columns = _COLUMNS.replace(", updated_at", "")
        updates = ", ".join("%s = EXCLUDED.%s" % (c, c) for c in columns.split(", "))
        with self._conn.cursor(row_factory=dict_row) as cur:
            row = cur.execute(
                "INSERT INTO applicant_profiles (user_id, " + columns + ") "
                "VALUES (" + ", ".join(["%s"] * len(values)) + ") "
                "ON CONFLICT (user_id) DO UPDATE SET " + updates + ", updated_at = now() "
                "RETURNING " + _COLUMNS,
                values,
            ).fetchone()
        return _out(row)
