"""The matching engine: one requirement against one applicant profile.

Pure Python: no database, no web framework, no clock (the day is an argument). The steps follow
the evaluation order of the design (section 2.10.1 of the proposal; the full text is not in the
repository, so the steps are those named in the task that asked for this module):

1. Status check. A record that is not Verified on `today` (Stale, Missing, Conflict, Unverified,
   or Verified without a Tier 1 source) is never compared: the result is Unknown with the reason.
2. Profile value check. If the profile has no value for the requirement, the result is Unknown
   and says what to enter. Nothing is assumed.
3. Normalisation. The applicant's value is brought to the requirement's terms: a GPA on another
   scale is converted to 4.0, and a score of the other language test (IELTS or TOEFL) is compared
   through the concordance table. Every result that rests on a conversion names it.
4. Operator evaluation. `operators.apply` compares the normalised value with the required one:
   at least, at most, equals, one of, exists, before a date.
5. Explanation. Every result carries a plain-language sentence with the numbers it used, so the
   applicant and the reviewer can see why, and not only what.

Outcomes: "met", "not_met", "pending" (a planned test or exam) and "unknown". `Match.actual` and
`Match.normalisation` keep the value that was compared and how it was obtained.
"""

from dataclasses import dataclass
from datetime import date
from typing import Any, Callable, Dict, List, Optional, Tuple

from app.domain.eligibility import LANGUAGE_TESTS, SECTIONS, Profile
from app.domain.matching.normalise import (
    GPA_RULE_SCALE,
    NormaliseError,
    convert_gpa,
    ielts_band_of_toefl,
    toefl_range_of_ielts,
)
from app.domain.matching.operators import Operator, OperatorError, apply
from app.domain.records import DataStatus, Requirement

MET, NOT_MET, PENDING, UNKNOWN = "met", "not_met", "pending", "unknown"


@dataclass(frozen=True)
class Match:
    outcome: str
    status: DataStatus  # the record's status on the day
    explanation: str
    operator: Optional[Operator] = None
    required: Any = None
    actual: Any = None  # the applicant's value after normalisation, None if there was none
    normalisation: Optional[str] = None  # how `actual` was obtained, when it was converted


def evaluate(profile: Profile, requirement: Requirement, today: date) -> Match:
    """The outcome of `requirement` for `profile` on `today`, with its explanation."""
    # 1. Status check
    status = requirement.effective_status(today)
    if status is not DataStatus.VERIFIED:
        return Match(
            UNKNOWN, status, _not_verified(requirement, status), required=requirement.value
        )
    handler = _HANDLERS.get(requirement.kind)
    if handler is None:
        return _unknown(status, requirement, "This kind of requirement cannot be evaluated yet.")
    try:
        operator = Operator.parse(requirement.operator)
        outcome, explanation, actual, note = handler(profile, requirement, operator)
    except (OperatorError, NormaliseError) as error:  # odd data is Unknown, never a crash
        return _unknown(status, requirement, "The values cannot be compared: %s" % error)
    return Match(outcome, status, explanation, operator, requirement.value, actual, note)


def _unknown(status: DataStatus, requirement: Requirement, why: str) -> Match:
    return Match(UNKNOWN, status, why, required=requirement.value)


def _not_verified(requirement: Requirement, status: DataStatus) -> str:
    if status is DataStatus.STALE:
        valid = requirement.valid_until
        when = "%d %s" % (valid.day, valid.strftime("%B %Y")) if valid else "an unknown date"
        return (
            "The source expired on %s. We cannot confirm this requirement until it is "
            "re-verified." % when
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


# --- step 5 helpers: explanation --------------------------------------------------------------

_HOLDS = {
    Operator.GTE: "is at least",
    Operator.LTE: "is at most",
    Operator.EQ: "equals",
    Operator.IN: "is one of",
    Operator.EXISTS: "is present",
    Operator.BEFORE: "is before",
}
_FAILS = {
    Operator.GTE: "is below the required",
    Operator.LTE: "is above the allowed",
    Operator.EQ: "does not equal",
    Operator.IN: "is not one of",
    Operator.EXISTS: "is missing",
    Operator.BEFORE: "is not before",
}


def number(value: Any) -> str:
    """3.0 -> "3", 6.5 -> "6.5"."""
    value = float(value)
    return str(int(value)) if value.is_integer() else str(value)


def _show(value: Any) -> str:
    if isinstance(value, (list, tuple, set, frozenset)):
        return ", ".join(_show(v) for v in value)
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, (int, float)):
        return number(value)
    if isinstance(value, date):
        return "%d %s" % (value.day, value.strftime("%B %Y"))
    return str(value)


def explain(subject: str, operator: Operator, holds: bool, actual: Any, required: Any,
            note: Optional[str] = None) -> str:  # fmt: skip
    """ "Your GPA 3.6 (converted from ...) is at least 3." / "... is below the required 3.5."."""
    mine = _show(actual) + (" (%s)" % note if note else "")
    verb = (_HOLDS if holds else _FAILS)[operator]
    if operator is Operator.EXISTS:
        return "Your %s %s." % (subject, verb)
    return "Your %s %s %s %s." % (subject, mine, verb, _show(required))


def _decide(operator: Operator, actual: Any, required: Any) -> str:
    """Step 4: MET or NOT_MET."""
    return MET if apply(operator, actual, required) else NOT_MET


_Result = Tuple[str, str, Any, Optional[str]]  # outcome, explanation, actual, normalisation note


def _stored_number(value: Any) -> float:
    """A number stored on the requirement. Text, a list or yes/no is bad data: OperatorError."""
    if isinstance(value, bool):
        raise OperatorError("The required value %r is not a number" % (value,))
    try:
        return float(value)
    except (TypeError, ValueError):
        raise OperatorError("The required value %r is not a number" % (value,)) from None


def _need(why: str) -> _Result:
    return UNKNOWN, why, None, None


# --- the six kinds of requirement -------------------------------------------------------------


def _gpa(profile: Profile, req: Requirement, op: Operator) -> _Result:
    # 2. profile value check
    if profile.gpa is None:
        return _need("Your GPA is not in your profile yet.")
    if profile.gpa_scale is None:
        return _need(
            "Say which scale your GPA is on (for example 4, 5 or 10), so it can be compared."
        )
    # 3. normalisation
    gpa = convert_gpa(profile.gpa, profile.gpa_scale)
    note = None
    if profile.gpa_scale != GPA_RULE_SCALE:
        note = "converted from %s on a %s-point scale, linear conversion to 4.0" % (
            number(profile.gpa),
            number(profile.gpa_scale),
        )
    # 4. operator, 5. explanation
    outcome = _decide(op, gpa, _stored_number(req.value))
    return outcome, explain("GPA", op, outcome == MET, gpa, req.value, note), gpa, note


def _degree(profile: Profile, req: Requirement, op: Operator) -> _Result:
    if not profile.current_degree:
        return _need("Your current degree is not in your profile yet.")
    outcome = _decide(op, profile.current_degree, req.value)
    text = explain("current degree", op, outcome == MET, profile.current_degree, req.value)
    return outcome, text, profile.current_degree, None


def _exam(profile: Profile, req: Requirement, op: Operator) -> _Result:
    passed = [e.name for e in profile.exams if e.state == "passed"]
    planned = [e.name for e in profile.exams if e.state != "passed"]
    wanted = req.value if isinstance(req.value, (list, tuple)) else [req.value]
    shown = " or ".join(str(w) for w in wanted)
    if apply(op, passed, req.value):
        return MET, "You have taken the %s." % shown, passed, None
    if apply(op, planned, req.value):
        return PENDING, "The %s is planned but not taken yet." % shown, planned, None
    return NOT_MET, "You have not taken the %s." % shown, passed, None


def _work(profile: Profile, req: Requirement, op: Operator) -> _Result:
    if profile.work_years is None:
        return _need("Your work experience is not in your profile yet.")
    if profile.work_field is None:
        return _need(
            "Say whether your work is in the same or a related field, because the programme may "
            "count only relevant experience."
        )
    # 3. normalisation: only relevant experience counts
    counted = 0 if profile.work_field == "other" else profile.work_years
    note = "work outside a related field is not counted" if profile.work_field == "other" else None
    outcome = _decide(op, counted, _stored_number(req.value))
    text = "You have %s relevant year(s), the minimum is %s." % (number(counted), number(req.value))
    if outcome == NOT_MET and note:
        text += " Work outside a related field is not counted."
    return outcome, text, counted, note


def _documents(profile: Profile, req: Requirement, op: Operator) -> _Result:
    if profile.documents_ready is None:
        return _need("Document readiness is not in your profile yet.")
    outcome = _decide(Operator.EQ, profile.documents_ready, True)
    text = (
        "You marked your documents as ready."
        if outcome == MET
        else "Your documents are not ready yet."
    )
    return outcome, text, profile.documents_ready, None


# --- language: IELTS and TOEFL as alternatives ------------------------------------------------


def _language(profile: Profile, req: Requirement, op: Operator) -> _Result:
    test = req.test
    required = _stored_number(req.value)
    direct = profile.language.get(test)
    candidates: List[_Result] = []
    if direct is not None and direct.score is not None:
        candidates.append(_language_direct(direct, req, op, test, required))
    for other in LANGUAGE_TESTS:
        result = profile.language.get(other)
        if other != test and result is not None and result.score is not None:
            candidates.append(_language_alternative(other, result.score, req, op, test, required))
    if candidates:
        # Any test that satisfies the requirement is enough; otherwise report the most
        # informative failure: a result that cannot be decided before a plain miss.
        for wanted in (MET, UNKNOWN, NOT_MET):
            for candidate in candidates:
                if candidate[0] == wanted:
                    return candidate
    if direct is not None and direct.planned:
        return PENDING, "You plan to take the test; the score is not available yet.", None, None
    return NOT_MET, "No language test score in your profile.", None, None


def _language_direct(direct, req: Requirement, op: Operator, test: str, required: float) -> _Result:
    score = direct.score
    outcome = _decide(op, score, required)
    name = "%s score" % test.upper()
    if outcome == NOT_MET or req.section_min is None:
        return outcome, explain(name, op, outcome == MET, score, required), score, None
    section_min = _stored_number(req.section_min)
    parts = [direct.sections.get(s) for s in SECTIONS]
    if any(p is None for p in parts):
        return UNKNOWN, (
            "This programme also requires at least %s in every section. Enter all four "
            "section scores." % number(section_min)
        ), score, None  # fmt: skip
    low = ["%s (%s)" % (s, number(direct.sections[s])) for s in SECTIONS
           if direct.sections[s] < section_min]  # fmt: skip
    if low:
        return NOT_MET, (
            "Your overall score is enough, but %s is below the section minimum %s."
            % (", ".join(low), number(section_min))
        ), score, None  # fmt: skip
    return MET, "Your score %s and every section are at least %s." % (
        number(score), number(section_min),
    ), score, None  # fmt: skip


def _language_alternative(
    other: str, score: float, req: Requirement, op: Operator, test: str, required: float
) -> _Result:
    """The applicant took `other`; the requirement names `test`. Compare through the table."""
    mine = "%s %s" % (other.upper(), number(score))
    if op is not Operator.GTE:
        return (
            UNKNOWN,
            "A %s score is only converted for an 'at least' requirement." % other.upper(),
            None,
            None,
        )
    if test == "ielts":  # applicant has TOEFL
        needed = toefl_range_of_ielts(required)
        if needed is None:
            return UNKNOWN, (
                "Your profile has %s, but IELTS %s is not in the equivalence table, so the "
                "scores cannot be compared." % (mine, number(required))
            ), None, None  # fmt: skip
        band = ielts_band_of_toefl(score)
        note = "TOEFL %s is IELTS %s on the equivalence table" % (
            number(score), number(band) if band else "below 5.0",
        )  # fmt: skip
        if score < needed[0]:
            return NOT_MET, (
                "Your %s is below %d, the TOEFL score that matches the required IELTS %s."
                % (mine, needed[0], number(required))
            ), score, note  # fmt: skip
        if band is None:  # not a whole TOEFL score, or above 120: no row of the table holds it
            return UNKNOWN, (
                "Your %s is not on the equivalence table, so it cannot be compared with IELTS."
                % mine
            ), None, None  # fmt: skip
        if req.section_min is not None:
            return UNKNOWN, (
                "Your %s matches the required IELTS %s overall, but the section minimum %s "
                "cannot be checked from TOEFL. Enter IELTS section scores if you have them."
                % (mine, number(required), number(req.section_min))
            ), score, note  # fmt: skip
        return MET, (
            "Your %s matches IELTS %s (TOEFL %d or more), the required level."
            % (mine, number(band), needed[0])
        ), score, note  # fmt: skip
    # the requirement names TOEFL; the applicant has IELTS
    span = toefl_range_of_ielts(score)
    if span is None:
        return UNKNOWN, (
            "Your profile has %s, which is not in the equivalence table, so it cannot be "
            "compared with TOEFL." % mine
        ), None, None  # fmt: skip
    note = "IELTS %s is TOEFL %d to %d on the equivalence table" % (number(score), span[0], span[1])
    if span[0] >= required:
        return MET, "Your %s is at least TOEFL %d, which meets the required %s." % (
            mine, span[0], number(required),
        ), score, note  # fmt: skip
    if span[1] < required:
        return NOT_MET, "Your %s is at most TOEFL %d, below the required %s." % (
            mine, span[1], number(required),
        ), score, note  # fmt: skip
    return UNKNOWN, (
        "Your %s is TOEFL %d to %d, and the required %s is inside that range, so the "
        "scores cannot be compared. A TOEFL score would settle it."
        % (mine, span[0], span[1], number(required))
    ), score, note  # fmt: skip


_HANDLERS: Dict[str, Callable[[Profile, Requirement, Operator], _Result]] = {
    "gpa_min": _gpa,
    "language_min": _language,
    "degree_required": _degree,
    "exam_required": _exam,
    "work_experience_min": _work,
    "documents_ready": _documents,
}
