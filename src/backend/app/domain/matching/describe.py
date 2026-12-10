"""Plain-language descriptions of a requirement, of the applicant's value and of a record's
verification, for the eligibility report. Pure functions, no database.

Every function returns a non-empty sentence fragment for every input, so a report can never
show a result without its rule, the applicant's value or the verification date.
"""

from datetime import date
from typing import Optional

from app.domain.eligibility import Profile
from app.domain.matching.engine import number
from app.domain.matching.normalise import GPA_RULE_SCALE, NormaliseError, convert_gpa
from app.domain.matching.operators import Operator, OperatorError
from app.domain.records import DataStatus, Requirement

DEGREE_NAME = {
    "high_school": "High school",
    "bachelor": "Bachelor's degree",
    "master": "Master's degree",
}
NO_RULE = "No rule is stored for this item yet."
NOT_IN_PROFILE = "Not in your profile yet."


def _day(value: Optional[date]) -> str:
    return "%d %s" % (value.day, value.strftime("%B %Y")) if value else "an unknown date"


def _phrase(requirement: Requirement) -> str:
    try:
        return Operator.parse(requirement.operator).phrase
    except OperatorError:
        return requirement.operator


def _names(value) -> str:
    items = value if isinstance(value, (list, tuple)) else [value]
    return " or ".join(DEGREE_NAME.get(v, str(v)) for v in items)


def rule_text(requirement: Requirement) -> str:
    """The rule the requirement sets, for example "GPA at least 3 on the 4.0 scale"."""
    if requirement.value is None:
        return NO_RULE
    kind, value = requirement.kind, requirement.value
    if kind == "gpa_min":
        return "GPA %s %s on the %s scale" % (
            _phrase(requirement),
            number(value),
            "4.0" if GPA_RULE_SCALE == 4 else GPA_RULE_SCALE,
        )
    if kind == "language_min":
        sections = (
            ", no section below %s" % number(requirement.section_min)
            if requirement.section_min is not None
            else ""
        )
        return "%s %s %s%s" % (
            str(requirement.test).upper(),
            _phrase(requirement),
            number(value),
            sections,
        )
    if kind == "degree_required":
        return "Current degree: %s" % _names(value)
    if kind == "exam_required":
        return "%s required" % _names(value)
    if kind == "work_experience_min":
        return "Work experience %s %s year(s)" % (_phrase(requirement), number(value))
    if kind == "documents_ready":
        return "All required documents prepared"
    return "%s %s %s" % (requirement.label, _phrase(requirement), value)


def applicant_value(profile: Profile, requirement: Requirement) -> Optional[str]:
    """What the profile says about this requirement, or None when it says nothing."""
    kind = requirement.kind
    if kind == "gpa_min":
        if profile.gpa is None or profile.gpa_scale is None:
            return None
        text = "%s on a %s-point scale" % (number(profile.gpa), number(profile.gpa_scale))
        if profile.gpa_scale != GPA_RULE_SCALE:
            try:
                text += " (%s on the 4.0 scale)" % number(
                    convert_gpa(profile.gpa, profile.gpa_scale)
                )
            except NormaliseError:
                text += " (outside its scale)"
        return text
    if kind == "language_min":
        parts = []
        for test in sorted(profile.language, key=lambda t: t != requirement.test):
            result = profile.language[test]
            if result.score is not None:
                parts.append("%s %s" % (test.upper(), number(result.score)))
            elif result.planned:
                parts.append("%s planned, no score yet" % test.upper())
        return ", ".join(parts) or None
    if kind == "degree_required":
        return DEGREE_NAME.get(profile.current_degree, profile.current_degree) or None
    if kind == "exam_required":
        if not profile.exams:
            return "No exams listed"
        return ", ".join("%s (%s)" % (e.name, e.state) for e in profile.exams)
    if kind == "work_experience_min":
        if profile.work_years is None:
            return None
        fields = {"same": "in the same field", "related": "in a related field"}
        fields["other"] = "in another field"
        field = fields.get(profile.work_field, "field not stated")
        return "%s year(s), %s" % (number(profile.work_years), field)
    if kind == "documents_ready":
        if profile.documents_ready is None:
            return None
        return "Ready" if profile.documents_ready else "Not ready"
    return None


def verification_text(requirement: Requirement, status: DataStatus) -> str:
    """When the record was verified and until when, or why it is not verified."""
    last = (
        " Last verified on %s." % _day(requirement.verified_at) if requirement.verified_at else ""
    )
    if status is DataStatus.VERIFIED:
        until = (
            "valid until %s" % _day(requirement.valid_until)
            if requirement.valid_until
            else "no end date"
        )
        return "Verified on %s, %s." % (_day(requirement.verified_at), until)
    if status is DataStatus.STALE:
        ended = (
            " The validity ended on %s." % _day(requirement.valid_until)
            if requirement.valid_until
            else ""
        )
        return "No longer valid.%s%s" % (ended, last)
    if status is DataStatus.MISSING:
        return "Not verified: no value is stored yet."
    if status is DataStatus.CONFLICT:
        return "Not verified: sources disagree.%s" % last
    return "Not verified yet.%s" % last
