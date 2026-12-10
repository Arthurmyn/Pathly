"""Rule, applicant value, verification text and the gap summary (DIP-39). No database."""

from datetime import date
from itertools import product

import pytest

from app.domain.eligibility import Exam, LanguageResult, Profile
from app.domain.matching import evaluate
from app.domain.matching.describe import (
    NO_RULE,
    applicant_value,
    rule_text,
    verification_text,
)
from app.domain.matching.summary import OUTCOMES, REASONS, reason_of, summarise
from app.domain.records import DataStatus, Requirement, Source

TODAY = date(2026, 12, 10)
TIER1 = Source("https://example.edu/admissions", "Official admissions page", 1)


def req(kind="gpa_min", value=3.0, status="verified", operator=None, **changes):
    row = {
        "kind": kind,
        "label": "A requirement",
        "operator": operator
        or {"degree_required": "in", "exam_required": "eq", "documents_ready": "eq"}.get(
            kind, "gte"
        ),
        "value": None if status == "missing" else value,
        "pathway": "Standard",
        "status": status,
        "source": TIER1,
        "verified_at": date(2026, 9, 1),
        "valid_until": date(2027, 3, 1),
        "conflict_note": "Faculty page says 6.0." if status == "conflict" else None,
    }
    row.update(changes)
    return Requirement(**row)


# --- the rule in words ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "requirement, text",
    [
        (req(value=3.5), "GPA at least 3.5 on the 4.0 scale"),
        (req(value=3.0), "GPA at least 3 on the 4.0 scale"),
        (req("language_min", 6.5, test="ielts"), "IELTS at least 6.5"),
        (
            req("language_min", 6.5, test="ielts", section_min=6.0),
            "IELTS at least 6.5, no section below 6",
        ),
        (req("language_min", 90, test="toefl"), "TOEFL at least 90"),
        (
            req("degree_required", ["bachelor", "master"]),
            "Current degree: Bachelor's degree or Master's degree",
        ),
        (req("exam_required", "GRE"), "GRE required"),
        (req("work_experience_min", 2), "Work experience at least 2 year(s)"),
        (req("documents_ready", True), "All required documents prepared"),
        (req(operator="lte", value=3.0), "GPA at most 3 on the 4.0 scale"),
    ],
)
def test_rule_text(requirement, text):
    assert rule_text(requirement) == text


def test_a_missing_value_still_has_a_rule_text():
    assert rule_text(req(status="missing")) == NO_RULE


# --- the applicant's value --------------------------------------------------------------------


@pytest.mark.parametrize(
    "requirement, profile, text",
    [
        (req(), Profile(gpa=3.5, gpa_scale=4), "3.5 on a 4-point scale"),
        (req(), Profile(gpa=4.5, gpa_scale=5), "4.5 on a 5-point scale (3.6 on the 4.0 scale)"),
        (req(), Profile(gpa=6, gpa_scale=5), "6 on a 5-point scale (outside its scale)"),
        (
            req("language_min", 6.5, test="ielts"),
            Profile(
                language={"toefl": LanguageResult(score=90), "ielts": LanguageResult(score=6.0)}
            ),
            "IELTS 6, TOEFL 90",  # the test the programme names first
        ),
        (
            req("language_min", 6.5, test="ielts"),
            Profile(language={"ielts": LanguageResult(planned=True)}),
            "IELTS planned, no score yet",
        ),
        (
            req("degree_required", ["bachelor"]),
            Profile(current_degree="bachelor"),
            "Bachelor's degree",
        ),
        (req("exam_required", "GRE"), Profile(), "No exams listed"),
        (
            req("exam_required", "GRE"),
            Profile(exams=[Exam("GRE", "planned"), Exam("GMAT", "passed")]),
            "GRE (planned), GMAT (passed)",
        ),
        (
            req("work_experience_min", 2),
            Profile(work_years=3, work_field="same"),
            "3 year(s), in the same field",
        ),
        (req("work_experience_min", 2), Profile(work_years=3), "3 year(s), field not stated"),
        (req("documents_ready", True), Profile(documents_ready=True), "Ready"),
        (req("documents_ready", True), Profile(documents_ready=False), "Not ready"),
    ],
)
def test_applicant_value(requirement, profile, text):
    assert applicant_value(profile, requirement) == text


@pytest.mark.parametrize(
    "requirement",
    [
        req(),
        req("language_min", 6.5, test="ielts"),
        req("degree_required", ["bachelor"]),
        req("work_experience_min", 2),
        req("documents_ready", True),
    ],
)
def test_an_empty_profile_has_no_value_for_the_requirement(requirement):
    assert applicant_value(Profile(), requirement) is None


# --- the verification text --------------------------------------------------------------------


@pytest.mark.parametrize(
    "status, requirement, fragments",
    [
        (DataStatus.VERIFIED, req(), ["Verified on 1 September 2026", "valid until 1 March 2027"]),
        (
            DataStatus.VERIFIED,
            req(valid_until=None),
            ["Verified on 1 September 2026", "no end date"],
        ),
        (
            DataStatus.STALE,
            req(status="stale"),
            ["No longer valid", "ended on 1 March 2027", "Last verified on 1 September 2026"],
        ),
        (
            DataStatus.UNVERIFIED,
            req(status="unverified", verified_at=None, valid_until=None),
            ["Not verified yet"],
        ),
        (DataStatus.UNVERIFIED, req(), ["Not verified yet", "Last verified on 1 September 2026"]),
        (
            DataStatus.MISSING,
            req(status="missing", verified_at=None, valid_until=None),
            ["no value is stored"],
        ),
        (
            DataStatus.CONFLICT,
            req(status="conflict", verified_at=None, valid_until=None),
            ["sources disagree"],
        ),
    ],
)
def test_verification_text(status, requirement, fragments):
    text = verification_text(requirement, status)
    assert text and all(f in text for f in fragments), text


def test_every_status_gives_a_verification_text_even_without_dates():
    bare = req(status="unverified", verified_at=None, valid_until=None)
    for status in DataStatus:
        assert verification_text(bare, status).strip()


# --- reasons and the summary ------------------------------------------------------------------


def test_reason_of_covers_every_outcome_and_status():
    for outcome, status, has_value in product(OUTCOMES, DataStatus, (True, False)):
        reason = reason_of(outcome, status, has_value)
        if outcome == "met":
            assert reason is None
        else:
            assert reason in REASONS
    assert reason_of("not_met", DataStatus.VERIFIED, True) == "requirement_not_met"
    assert reason_of("pending", DataStatus.VERIFIED, True) == "planned_not_taken"
    assert reason_of("unknown", DataStatus.VERIFIED, False) == "profile_value_missing"
    assert reason_of("unknown", DataStatus.VERIFIED, True) == "cannot_compare"
    for status in (
        DataStatus.STALE,
        DataStatus.UNVERIFIED,
        DataStatus.MISSING,
        DataStatus.CONFLICT,
    ):
        assert reason_of("unknown", status, True) == "record_" + status.value
        assert (
            reason_of("unknown", status, False) == "record_" + status.value
        )  # the record comes first


def test_summarise_counts_each_outcome_on_its_own_and_groups_gaps_by_reason():
    rows = [
        (1, "GPA", "met", None),
        (2, "IELTS", "not_met", "requirement_not_met"),
        (3, "GRE", "pending", "planned_not_taken"),
        (4, "Work", "unknown", "profile_value_missing"),
        (5, "Degree", "unknown", "record_stale"),
        (6, "Documents", "unknown", "record_stale"),
        (7, "Other", "not_met", "requirement_not_met"),
    ]
    summary = summarise(rows)
    assert (summary.total, summary.counts) == (
        7,
        {"met": 1, "not_met": 2, "pending": 1, "unknown": 3},
    )
    assert not summary.all_met
    assert [g.reason for g in summary.gaps] == [
        "requirement_not_met", "planned_not_taken", "profile_value_missing", "record_stale",
    ]  # fmt: skip
    stale = summary.gaps[-1]
    assert [(i.requirement_id, i.label) for i in stale.requirements] == [
        (5, "Degree"),
        (6, "Documents"),
    ]
    assert stale.outcome_counts == {"unknown": 2} and stale.title and stale.action
    assert sum(len(g.requirements) for g in summary.gaps) == 6  # Met is not a gap


def test_unknown_is_never_counted_as_met():
    summary = summarise([(1, "A", "unknown", "profile_value_missing")])
    assert (summary.counts["met"], summary.counts["unknown"], summary.all_met) == (0, 1, False)
    assert summary.gaps[0].outcome_counts == {"unknown": 1}


def test_all_met_needs_at_least_one_requirement_and_all_met():
    assert summarise([(1, "A", "met", None), (2, "B", "met", None)]).all_met
    assert not summarise([]).all_met
    assert summarise([]).total == 0 and summarise([]).gaps == []


@pytest.mark.parametrize(
    "row",
    [
        (1, "A", "maybe", None),  # unknown outcome name
        (1, "A", "met", "requirement_not_met"),  # a Met row has no gap reason
        (1, "A", "unknown", None),  # a gap needs a reason
        (1, "A", "unknown", "whatever"),
    ],
)
def test_summarise_refuses_inconsistent_rows(row):
    with pytest.raises(ValueError):
        summarise([row])


def test_the_engine_and_the_reasons_agree_on_unverified_records():
    # Whatever the profile, a record that is not Verified today is Unknown with a record reason.
    profile = Profile(gpa=4.0, gpa_scale=4, current_degree="bachelor", documents_ready=True)
    for status in ("unverified", "stale", "missing", "conflict"):
        requirement = req(status=status)
        match = evaluate(profile, requirement, TODAY)
        reason = reason_of(match.outcome, match.status, True)
        assert (match.outcome, reason) == ("unknown", "record_" + status)
