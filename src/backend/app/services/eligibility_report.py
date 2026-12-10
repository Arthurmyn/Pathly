"""The eligibility report of one application (DIP-39): the matching engine run live.

The report is computed on the request, from the stored profile and the programme's records as
they are today, so it never shows a status that has since changed. It does not read or write
`eligibility_results` (a stored copy of the outcomes, which has neither the rule nor the
applicant's value).
"""

from datetime import date
from typing import Optional

import psycopg

from app.domain.eligibility import Profile
from app.domain.matching import evaluate
from app.domain.matching.describe import (
    NOT_IN_PROFILE,
    applicant_value,
    rule_text,
    verification_text,
)
from app.domain.matching.summary import reason_of, summarise
from app.repositories.profiles import ProfileRepository, to_domain
from app.repositories.records import requirement_record
from app.schemas.eligibility import (
    EligibilityReport,
    Gap,
    GapItem,
    ProgrammeRef,
    RequirementResult,
    SourceRef,
    Summary,
    Verification,
)


def build_report(
    conn: psycopg.Connection,
    user_id: int,
    application_id: int,
    today: date,
    pathway: Optional[str] = None,
) -> Optional[EligibilityReport]:
    """The report for the user's own application, or None if there is no such application."""
    application = conn.execute(
        "SELECT a.id, p.id AS programme_id, p.slug, p.name FROM applications a "
        "JOIN programmes p ON p.id = a.programme_id WHERE a.id = %s AND a.user_id = %s",
        (application_id, user_id),
    ).fetchone()
    if application is None:
        return None
    saved = ProfileRepository(conn).get(user_id)
    profile = to_domain(saved) if saved else Profile()
    rows = conn.execute(
        "SELECT r.*, s.url, s.title, s.tier FROM requirements r "
        "JOIN sources s ON s.id = r.source_id "
        "WHERE r.programme_id = %s AND (%s::text IS NULL OR r.pathway = %s) "
        "ORDER BY r.pathway, r.id",
        (application["programme_id"], pathway, pathway),
    ).fetchall()

    results, summary_rows = [], []
    for row in rows:
        requirement = requirement_record(row)
        match = evaluate(profile, requirement, today)
        mine = applicant_value(profile, requirement)
        reason = reason_of(match.outcome, match.status, mine is not None)
        summary_rows.append((row["id"], row["label"], match.outcome, reason))
        results.append(
            RequirementResult(
                requirement_id=row["id"],
                kind=row["kind"],
                label=row["label"],
                pathway=row["pathway"],
                outcome=match.outcome,
                rule=rule_text(requirement),
                applicant_value=mine or NOT_IN_PROFILE,
                profile_has_value=mine is not None,
                explanation=match.explanation,
                source=SourceRef(url=row["url"], title=row["title"], tier=row["tier"]),
                verification=Verification(
                    status=match.status.value,
                    verified_at=row["verified_at"],
                    valid_until=row["valid_until"],
                    text=verification_text(requirement, match.status),
                ),
                gap_reason=reason,
                required=row["value"],
                compared_value=match.actual,
                normalisation=match.normalisation,
            )
        )
    summary = summarise(summary_rows)
    return EligibilityReport(
        application_id=application["id"],
        programme=ProgrammeRef(
            id=application["programme_id"], slug=application["slug"], name=application["name"]
        ),
        evaluated_on=today,
        profile_saved=saved is not None,
        summary=Summary(
            total=summary.total,
            met=summary.counts["met"],
            not_met=summary.counts["not_met"],
            pending=summary.counts["pending"],
            unknown=summary.counts["unknown"],
            all_met=summary.all_met,
            gaps=[
                Gap(
                    reason=g.reason,
                    title=g.title,
                    action=g.action,
                    outcome_counts=g.outcome_counts,
                    requirements=[
                        GapItem(requirement_id=i.requirement_id, label=i.label)
                        for i in g.requirements
                    ],
                )
                for g in summary.gaps
            ],
        ),
        results=results,
    )
