"""Recompute stored eligibility results (DIP-36).

`eligibility_results` keeps the latest outcome of every requirement for every application. After
the profile changes, `recompute_for_user` evaluates each application of the user again with the
rules in app/domain/eligibility.py and replaces the stored rows, all in the caller's transaction:
the profile and its results are saved together or not at all.
"""

from datetime import date

import psycopg
from psycopg.rows import dict_row

from app.domain.eligibility import Profile, evaluate
from app.repositories.records import requirement_record


def recompute_for_user(
    conn: psycopg.Connection, user_id: int, profile: Profile, today: date
) -> int:
    """Evaluate every application of the user on `today`; return the number of results written."""
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(
            "SELECT a.id AS application_id, r.id AS requirement_id, r.kind, r.label, r.operator, "
            "r.value, r.pathway, r.status, r.verified_at, r.valid_until, r.conflict_note, "
            "r.test, r.section_min, r.unit, s.url, s.title, s.tier "
            "FROM applications a "
            "JOIN requirements r ON r.programme_id = a.programme_id "
            "JOIN sources s ON s.id = r.source_id "
            "WHERE a.user_id = %s ORDER BY a.id, r.id",
            (user_id,),
        ).fetchall()
        results = []
        for row in rows:
            result = evaluate(profile, requirement_record(row), today)
            results.append(
                (
                    row["application_id"],
                    row["requirement_id"],
                    result.outcome,
                    result.status.value,
                    result.explanation,
                    today,
                )
            )
        if results:
            cur.executemany(
                "INSERT INTO eligibility_results "
                "(application_id, requirement_id, outcome, status, explanation, evaluated_on) "
                "VALUES (%s, %s, %s, %s, %s, %s) "
                "ON CONFLICT (application_id, requirement_id) DO UPDATE SET "
                "outcome = EXCLUDED.outcome, status = EXCLUDED.status, "
                "explanation = EXCLUDED.explanation, evaluated_on = EXCLUDED.evaluated_on",
                results,
            )
    return len(results)
