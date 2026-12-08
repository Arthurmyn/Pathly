"""Eligibility rules ported from src/frontend/lib/eligibility.ts (DIP-36). No database."""

from datetime import date

import pytest

from app.domain.eligibility import Exam, LanguageResult, Profile, evaluate
from app.domain.records import Requirement, Source

TODAY = date(2026, 12, 10)
TIER1 = Source("https://example.edu/admissions", "Official admissions page", 1)
TIER2 = Source("https://news.example/post", "News article", 2)
EMPTY = Profile()


def req(kind="gpa_min", value=3.0, status="verified", **changes):
    row = {
        "kind": kind,
        "label": "A requirement",
        "operator": {"degree_required": "in", "exam_required": "eq", "documents_ready": "eq"}.get(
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


def outcome(profile, requirement):
    return evaluate(profile, requirement, TODAY).outcome


def gpa(value, scale=4):
    return Profile(gpa=value, gpa_scale=scale)


def ielts(score=None, planned=False, **sections):
    return Profile(language={"ielts": LanguageResult(score, planned, sections)})


# --- record status first -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "status, changes, text",
    [
        ("unverified", {"verified_at": None, "valid_until": None}, "not been verified"),
        ("stale", {}, "expired on 1 March 2027"),
        ("missing", {}, "No value is stored"),
        ("conflict", {}, "Faculty page says 6.0."),
    ],
)
def test_a_record_that_is_not_verified_is_unknown_even_for_a_strong_profile(status, changes, text):
    result = evaluate(gpa(4.0), req(status=status, **changes), TODAY)
    assert result.outcome == "unknown"
    assert result.status.value == status
    assert text in result.explanation


def test_an_expired_or_secondary_verified_record_is_unknown():
    expired = evaluate(gpa(4.0), req(valid_until=date(2026, 12, 9)), TODAY)
    assert (expired.outcome, expired.status.value) == ("unknown", "stale")
    secondary = evaluate(gpa(4.0), req(source=TIER2), TODAY)
    assert (secondary.outcome, secondary.status.value) == ("unknown", "unverified")


# --- GPA -----------------------------------------------------------------------------------------


def test_gpa_on_the_4_point_scale_is_compared():
    assert outcome(gpa(3.5), req()) == "met"
    assert outcome(gpa(3.0), req()) == "met"
    assert outcome(gpa(2.99), req()) == "not_met"
    assert evaluate(gpa(3.5), req(), TODAY).explanation == "Your GPA 3.5 is at least 3."


def test_a_missing_gpa_is_unknown():
    assert outcome(EMPTY, req()) == "unknown"


@pytest.mark.parametrize("value, scale", [(85, 100), (4.5, 5), (3.9, 4.3)])
def test_a_gpa_on_another_scale_is_not_converted(value, scale):
    result = evaluate(gpa(value, scale), req(), TODAY)
    assert result.outcome == "unknown"
    assert "not converted automatically" in result.explanation


# --- language ------------------------------------------------------------------------------------


def lang(value=6.5, section_min=None, test="ielts"):
    return req("language_min", value, test=test, section_min=section_min)


def test_a_language_score_is_compared_with_the_named_test():
    assert outcome(ielts(7.0), lang()) == "met"
    assert outcome(ielts(6.0), lang()) == "not_met"


def test_section_minimums_need_all_four_sections():
    four = {"listening": 7, "reading": 7, "writing": 6, "speaking": 7}
    assert outcome(ielts(7.0, listening=7), lang(section_min=6)) == "unknown"
    assert outcome(ielts(7.0, **four), lang(section_min=6)) == "met"
    result = evaluate(ielts(7.0, **four), lang(section_min=6.5), TODAY)
    assert result.outcome == "not_met"
    assert "writing (6)" in result.explanation


def test_a_planned_test_is_pending():
    assert outcome(ielts(planned=True), lang()) == "pending"


def test_another_test_is_not_treated_as_equivalent():
    toefl = Profile(language={"toefl": LanguageResult(110)})
    result = evaluate(toefl, lang(), TODAY)
    assert result.outcome == "unknown"
    assert "TOEFL" in result.explanation and "IELTS" in result.explanation


def test_no_language_score_is_not_met():
    assert outcome(EMPTY, lang()) == "not_met"


# --- degree, exams, work, documents --------------------------------------------------------------


def test_degree():
    degree = req("degree_required", ["bachelor", "master"])
    assert outcome(Profile(current_degree="bachelor"), degree) == "met"
    assert outcome(Profile(current_degree="high_school"), degree) == "not_met"
    assert outcome(EMPTY, degree) == "unknown"


def test_exams():
    gre = req("exam_required", "GRE")
    assert outcome(Profile(exams=[Exam("gre", "passed")]), gre) == "met"
    assert outcome(Profile(exams=[Exam("GRE", "planned")]), gre) == "pending"
    assert outcome(EMPTY, gre) == "not_met"


def test_work_experience_counts_only_related_years():
    work = req("work_experience_min", 2)
    assert outcome(Profile(work_years=3, work_field="related"), work) == "met"
    assert outcome(Profile(work_years=1, work_field="same"), work) == "not_met"
    unrelated = evaluate(Profile(work_years=5, work_field="other"), work, TODAY)
    assert unrelated.outcome == "not_met"
    assert "not counted" in unrelated.explanation
    assert outcome(Profile(work_years=5), work) == "unknown"
    assert outcome(EMPTY, work) == "unknown"


def test_documents():
    docs = req("documents_ready", True)
    assert outcome(Profile(documents_ready=True), docs) == "met"
    assert outcome(Profile(documents_ready=False), docs) == "not_met"
    assert outcome(EMPTY, docs) == "unknown"
