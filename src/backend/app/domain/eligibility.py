"""Deterministic, explainable eligibility matching (FR-08, NFR-04). Plain Python, no database.

A port of `evaluateRequirement` in src/frontend/lib/eligibility.ts, so the demo and the backend
give the same outcome for the same profile and requirement:
- a requirement whose record is not Verified on the evaluation day is Unknown, with the reason;
- otherwise the profile is compared with the requirement: Met, Not met, Pending (a planned test
  or exam) or Unknown (the profile does not say enough).
One rule is new in the backend: the GPA is compared only when it is on the 4.0 scale the
requirements use. A GPA on another scale is Unknown, as a score of another language test is;
scales and tests are never converted automatically.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional

from app.domain.records import DataStatus, Requirement

DEGREE_LEVELS = ("high_school", "bachelor", "master")
LANGUAGE_TESTS = ("ielts", "toefl")
SECTIONS = ("listening", "reading", "writing", "speaking")
GPA_SCALE_OF_RULES = 4


@dataclass(frozen=True)
class LanguageResult:
    """One language test in the profile: a score, a plan to take it, or both."""

    score: Optional[float] = None
    planned: bool = False
    # IELTS only: listening, reading, writing, speaking. Missing keys are unknown.
    sections: Dict[str, Optional[float]] = field(default_factory=dict)


@dataclass(frozen=True)
class Exam:
    name: str
    state: str  # "passed" or "planned"


@dataclass(frozen=True)
class Profile:
    """The parts of the applicant profile the rules read. None means "not in the profile"."""

    current_degree: Optional[str] = None
    gpa: Optional[float] = None
    gpa_scale: Optional[float] = None
    language: Dict[str, LanguageResult] = field(default_factory=dict)
    exams: List[Exam] = field(default_factory=list)
    work_years: Optional[float] = None
    work_field: Optional[str] = None  # "same", "related" or "other"
    documents_ready: Optional[bool] = None


@dataclass(frozen=True)
class Result:
    outcome: str  # "met", "not_met", "pending" or "unknown"
    status: DataStatus  # the record's status on the evaluation day
    explanation: str


def _number(value) -> str:
    """3.0 -> "3", 6.5 -> "6.5", as the frontend prints numbers."""
    value = float(value)
    return str(int(value)) if value.is_integer() else str(value)


def _day(value: Optional[date]) -> str:
    return "%d %s" % (value.day, value.strftime("%B %Y")) if value else "an unknown date"


def evaluate(profile: Profile, requirement: Requirement, today: date) -> Result:
    """The outcome of one requirement for this profile on `today`."""
    status = requirement.effective_status(today)
    if status is not DataStatus.VERIFIED:
        return Result("unknown", status, _not_verified(requirement, status))
    outcome, why = _compare(profile, requirement)
    return Result(outcome, status, why)


def _not_verified(requirement: Requirement, status: DataStatus) -> str:
    if status is DataStatus.STALE:
        return (
            "The source expired on %s. We cannot confirm this requirement until it is "
            "re-verified." % _day(requirement.valid_until)
        )
    if status is DataStatus.MISSING:
        return "No value is stored for this requirement yet, so we cannot decide."
    if status is DataStatus.CONFLICT:
        return requirement.conflict_note or (
            "Two sources disagree, so we cannot decide until an administrator resolves it."
        )
    return (
        "This value has not been verified against an official source, so it is not used as a fact."
    )


def _compare(profile: Profile, req: Requirement):
    kind = req.kind
    if kind == "gpa_min":
        return _gpa(profile, req)
    if kind == "language_min":
        return _language(profile, req)
    if kind == "degree_required":
        if not profile.current_degree:
            return "unknown", "Your current degree is not in your profile yet."
        if profile.current_degree in req.value:
            return "met", "Your current degree is accepted."
        return "not_met", "Your current degree is not among the accepted degrees."
    if kind == "exam_required":
        name = str(req.value)
        exam = next(
            (e for e in profile.exams if e.name.strip().lower() == name.strip().lower()), None
        )
        if exam is None:
            return "not_met", "You have not taken the %s." % name
        if exam.state == "passed":
            return "met", "You have taken the %s." % name
        return "pending", "The %s is planned but not taken yet." % name
    if kind == "work_experience_min":
        return _work(profile, req)
    if kind == "documents_ready":
        if profile.documents_ready is None:
            return "unknown", "Document readiness is not in your profile yet."
        if profile.documents_ready:
            return "met", "You marked your documents as ready."
        return "not_met", "Your documents are not ready yet."
    raise ValueError("Unknown requirement kind: %r" % (kind,))


def _gpa(profile: Profile, req: Requirement):
    if profile.gpa is None:
        return "unknown", "Your GPA is not in your profile yet."
    if profile.gpa_scale != GPA_SCALE_OF_RULES:
        return "unknown", (
            "Your GPA is on a %s-point scale, but this requirement uses the 4.0 scale. "
            "Scales are not converted automatically." % _number(profile.gpa_scale)
        )
    required = _number(req.value)
    if profile.gpa >= float(req.value):
        return "met", "Your GPA %s is at least %s." % (_number(profile.gpa), required)
    return "not_met", "Your GPA %s is below the required %s." % (_number(profile.gpa), required)


def _language(profile: Profile, req: Requirement):
    test = req.test
    mine = profile.language.get(test)
    other = next(
        (
            t
            for t in LANGUAGE_TESTS
            if t != test and profile.language.get(t) and profile.language[t].score is not None
        ),
        None,
    )
    required = _number(req.value)
    if mine is not None and mine.score is not None:
        score = _number(mine.score)
        if mine.score < float(req.value):
            return "not_met", "Your score %s is below the required %s." % (score, required)
        if req.section_min is not None:
            section_min = _number(req.section_min)
            parts = [mine.sections.get(s) for s in SECTIONS]
            if any(p is None for p in parts):
                return "unknown", (
                    "This programme also requires at least %s in every section. Enter all four "
                    "section scores." % section_min
                )
            low = [
                "%s (%s)" % (s, _number(mine.sections[s]))
                for s in SECTIONS
                if mine.sections[s] < float(req.section_min)
            ]
            if low:
                return "not_met", (
                    "Your overall score is enough, but %s is below the section minimum %s."
                    % (", ".join(low), section_min)
                )
            return "met", "Your score %s and every section are at least %s." % (
                score,
                section_min,
            )
        return "met", "Your score %s is at least %s." % (score, required)
    if mine is not None and mine.planned:
        return "pending", "You plan to take the test; the score is not available yet."
    if other:
        return "unknown", (
            "Your profile has %s, but this programme states %s. Equivalence is not decided "
            "automatically." % (other.upper(), str(test).upper())
        )
    return "not_met", "No language test score in your profile."


def _work(profile: Profile, req: Requirement):
    if profile.work_years is None:
        return "unknown", "Your work experience is not in your profile yet."
    if profile.work_field is None:
        return "unknown", (
            "Say whether your work is in the same or a related field, because the programme may "
            "count only relevant experience."
        )
    counted = 0 if profile.work_field == "other" else profile.work_years
    note = " Work outside a related field is not counted." if profile.work_field == "other" else ""
    text = "You have %s relevant year(s), the minimum is %s." % (
        _number(counted),
        _number(req.value),
    )
    if counted >= float(req.value):
        return "met", text
    return "not_met", text + note
