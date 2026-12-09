"""Matching engine: the evaluation steps for each kind of requirement (DIP-37). No database."""

import ast
from datetime import date
from pathlib import Path

import pytest

from app.domain.eligibility import Exam, LanguageResult, Profile
from app.domain.matching import Match, Operator, evaluate
from app.domain.records import DataStatus, Requirement, Source

TODAY = date(2026, 12, 10)
TIER1 = Source("https://example.edu/admissions", "Official admissions page", 1)
TIER2 = Source("https://news.example/post", "News article", 2)
ALL_SECTIONS = {"listening": 7.0, "reading": 7.0, "writing": 6.5, "speaking": 6.5}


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


def language(kind_value=6.5, test="ielts", **changes):
    return req("language_min", kind_value, test=test, **changes)


def check(profile, requirement, outcome, today=TODAY):
    match = evaluate(profile, requirement, today)
    assert isinstance(match, Match)
    assert match.outcome == outcome, match
    assert match.explanation.strip() and match.explanation.endswith((".", "?")), match
    return match


# --- step 1: status check ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "build, status",
    [
        (lambda: req(status="unverified"), DataStatus.UNVERIFIED),
        (lambda: req(status="stale"), DataStatus.STALE),
        (lambda: req(status="missing"), DataStatus.MISSING),
        (lambda: req(status="conflict"), DataStatus.CONFLICT),
        (lambda: req(source=TIER2), DataStatus.UNVERIFIED),  # Verified, but not a Tier 1 source
        (lambda: req(valid_until=date(2026, 12, 9)), DataStatus.STALE),  # the day before today
    ],
)
def test_a_record_that_is_not_verified_today_is_unknown_even_if_the_profile_matches(build, status):
    profile = Profile(gpa=4.0, gpa_scale=4)
    match = check(profile, build(), "unknown")
    assert match.status is status
    assert match.actual is None  # the profile was not even read


def test_each_status_gives_its_own_reason():
    profile = Profile(gpa=4.0, gpa_scale=4)
    reasons = {s: evaluate(profile, req(status=s), TODAY).explanation
               for s in ("unverified", "stale", "missing", "conflict")}  # fmt: skip
    assert len(set(reasons.values())) == 4
    assert "re-verified" in reasons["stale"]
    assert reasons["conflict"] == "Faculty page says 6.0."
    assert "No value is stored" in reasons["missing"]
    assert "not been verified" in reasons["unverified"]


def test_the_validity_boundary_is_the_last_valid_day():
    profile = Profile(gpa=4.0, gpa_scale=4)
    last_day = req(valid_until=TODAY)
    assert evaluate(profile, last_day, TODAY).outcome == "met"
    assert evaluate(profile, last_day, date(2026, 12, 11)).outcome == "unknown"
    assert evaluate(profile, last_day, date(2026, 12, 11)).status is DataStatus.STALE
    assert "10 December 2026" in evaluate(profile, last_day, date(2026, 12, 11)).explanation


# --- step 2: profile value check --------------------------------------------------------------


@pytest.mark.parametrize(
    "requirement, profile, fragment",
    [
        (req(), Profile(), "GPA is not in your profile"),
        (req(), Profile(gpa=3.5), "Say which scale"),
        (req("degree_required", ["bachelor"]), Profile(), "current degree is not in your profile"),
        (req("work_experience_min", 2), Profile(), "work experience is not in your profile"),
        (req("work_experience_min", 2), Profile(work_years=3), "same or a related field"),
        (req("documents_ready", True), Profile(), "Document readiness is not in your profile"),
    ],
)
def test_a_missing_profile_value_is_unknown_and_says_what_to_enter(requirement, profile, fragment):
    match = check(profile, requirement, "unknown")
    assert fragment in match.explanation
    assert match.status is DataStatus.VERIFIED


# --- GPA: normalisation and operators ---------------------------------------------------------


@pytest.mark.parametrize(
    "gpa, scale, outcome, actual",
    [
        (3.0, 4, "met", 3.0),  # on the boundary
        (2.99, 4, "not_met", 2.99),
        (3.01, 4, "met", 3.01),
        (3.75, 5, "met", 3.0),  # 3.75 of 5 is exactly 3.0 of 4
        (3.74, 5, "not_met", 2.99),
        (7.5, 10, "met", 3.0),
        (7.4, 10, "not_met", 2.96),
        (75, 100, "met", 3.0),
    ],
)
def test_gpa_on_another_scale_is_converted_to_the_4_point_scale(gpa, scale, outcome, actual):
    match = check(Profile(gpa=gpa, gpa_scale=scale), req(value=3.0), outcome)
    assert match.actual == actual
    if scale != 4:
        assert (
            "converted from" in match.normalisation
            and "%s-point scale" % scale in match.explanation
        )
        assert "linear" in match.normalisation
    else:
        assert match.normalisation is None and "converted" not in match.explanation


def test_the_gpa_explanation_names_the_numbers():
    match = check(Profile(gpa=4.5, gpa_scale=5), req(value=3.5), "met")
    assert match.explanation == (
        "Your GPA 3.6 (converted from 4.5 on a 5-point scale, linear conversion to 4.0) "
        "is at least 3.5."
    )
    miss = check(Profile(gpa=3.0, gpa_scale=4), req(value=3.5), "not_met")
    assert miss.explanation == "Your GPA 3 is below the required 3.5."
    assert (miss.operator, miss.required, miss.actual) == (Operator.GTE, 3.5, 3.0)


def test_a_gpa_outside_its_scale_is_unknown_not_an_error():
    match = check(Profile(gpa=5.5, gpa_scale=5), req(), "unknown")
    assert "outside the 0 to 5 scale" in match.explanation


def test_at_most_works_for_a_gpa_requirement_too():
    ceiling = req(operator="lte", value=3.0)
    check(Profile(gpa=2.0, gpa_scale=4), ceiling, "met")
    check(Profile(gpa=3.5, gpa_scale=4), ceiling, "not_met")


# --- language: IELTS and TOEFL as alternatives ------------------------------------------------


def lang(test, score, **kw):
    return Profile(language={test: LanguageResult(score=score, **kw)})


@pytest.mark.parametrize("score, outcome", [(6.0, "not_met"), (6.5, "met"), (7.0, "met")])
def test_the_same_test_is_compared_directly(score, outcome):
    match = check(lang("ielts", score), language(6.5), outcome)
    assert match.normalisation is None


@pytest.mark.parametrize(
    "toefl, outcome",
    [(78, "not_met"), (79, "met"), (93, "met"), (100, "met"), (46, "not_met")],
)
def test_toefl_is_an_alternative_for_an_ielts_requirement(toefl, outcome):
    match = check(lang("toefl", toefl), language(6.5), outcome)
    assert "equivalence table" in match.normalisation
    assert "TOEFL %d" % toefl in match.explanation


@pytest.mark.parametrize(
    "ielts, outcome",
    [(7.5, "met"), (7.0, "unknown"), (6.5, "not_met"), (8.0, "met"), (5.5, "not_met")],
)
def test_ielts_is_an_alternative_for_a_toefl_requirement(ielts, outcome):
    # TOEFL 100: IELTS 7.0 spans TOEFL 94 to 101, so it cannot be decided; 7.5 starts at 102.
    match = check(lang("ielts", ielts), language(100, test="toefl"), outcome)
    assert "equivalence table" in match.normalisation
    if outcome == "unknown":
        assert "inside that range" in match.explanation


def test_either_test_is_enough():
    both = Profile(language={"ielts": LanguageResult(score=6.0), "toefl": LanguageResult(score=85)})
    match = check(both, language(6.5), "met")  # IELTS 6.0 is not enough, TOEFL 85 is
    assert "TOEFL" in match.explanation
    direct = Profile(
        language={"ielts": LanguageResult(score=7.0), "toefl": LanguageResult(score=50)}
    )
    assert check(direct, language(6.5), "met").normalisation is None  # the direct score wins


def test_when_no_test_is_enough_the_undecidable_one_is_reported_before_a_plain_miss():
    mixed = Profile(
        language={"ielts": LanguageResult(score=7.0), "toefl": LanguageResult(score=50)}
    )
    assert check(
        mixed, language(100, test="toefl"), "unknown"
    )  # IELTS 7.0 cannot say; TOEFL 50 fails
    failing = Profile(
        language={"ielts": LanguageResult(score=5.0), "toefl": LanguageResult(score=50)}
    )
    check(failing, language(100, test="toefl"), "not_met")


def test_a_score_outside_the_table_is_unknown():
    check(lang("toefl", 90), language(4.5), "unknown")  # IELTS 4.5 is not in the table
    check(lang("ielts", 4.5), language(80, test="toefl"), "unknown")
    check(lang("ielts", 6.5), language(6.5, operator="lte", test="toefl"), "unknown")


@pytest.mark.parametrize(
    "sections, outcome, fragment",
    [
        (ALL_SECTIONS, "met", "every section"),
        (
            {"listening": 7.0, "reading": 7.0, "writing": 5.5, "speaking": 6.5},
            "not_met",
            "writing (5.5)",
        ),
        ({"listening": 7.0, "reading": 7.0}, "unknown", "Enter all four section scores"),
        ({}, "unknown", "Enter all four section scores"),
    ],
)
def test_the_ielts_section_minimum(sections, outcome, fragment):
    profile = lang("ielts", 7.0, sections=sections)
    match = check(profile, language(6.5, section_min=6.0), outcome)
    assert fragment in match.explanation


def test_the_section_minimum_cannot_be_checked_from_a_toefl_score():
    match = check(lang("toefl", 90), language(6.5, section_min=6.0), "unknown")
    assert "cannot be checked from TOEFL" in match.explanation
    check(lang("toefl", 60), language(6.5, section_min=6.0), "not_met")  # overall already fails


def test_a_planned_test_is_pending_and_no_test_is_not_met():
    check(Profile(language={"ielts": LanguageResult(planned=True)}), language(6.5), "pending")
    check(Profile(), language(6.5), "not_met")
    # A score of the other test settles it before the plan of this one does.
    other = Profile(
        language={"ielts": LanguageResult(planned=True), "toefl": LanguageResult(score=90)}
    )
    check(other, language(6.5), "met")


# --- degree, exam, work, documents ------------------------------------------------------------


def test_degree_is_one_of_the_accepted_degrees():
    accepted = req("degree_required", ["bachelor", "master"])
    assert check(Profile(current_degree="master"), accepted, "met")
    assert check(Profile(current_degree="Bachelor "), accepted, "met")
    miss = check(Profile(current_degree="high_school"), accepted, "not_met")
    assert miss.explanation == ("Your current degree high_school is not one of bachelor, master.")


def test_an_exam_is_met_pending_or_not_met():
    gre = req("exam_required", "GRE")
    check(Profile(exams=[Exam("gre", "passed")]), gre, "met")
    check(Profile(exams=[Exam("GRE", "planned")]), gre, "pending")
    check(Profile(exams=[Exam("GMAT", "passed")]), gre, "not_met")
    check(Profile(), gre, "not_met")
    assert check(Profile(exams=[Exam("GRE", "passed")]), gre, "met").explanation == (
        "You have taken the GRE."
    )
    either = req("exam_required", ["GRE", "GMAT"], operator="in")
    check(Profile(exams=[Exam("GMAT", "passed")]), either, "met")


def test_work_experience_counts_only_relevant_years():
    two_years = req("work_experience_min", 2)
    check(Profile(work_years=2, work_field="same"), two_years, "met")  # the boundary
    check(Profile(work_years=1.5, work_field="related"), two_years, "not_met")
    other = check(Profile(work_years=5, work_field="other"), two_years, "not_met")
    assert other.actual == 0 and "not counted" in other.explanation
    assert other.normalisation == "work outside a related field is not counted"


def test_documents_must_be_ready():
    documents = req("documents_ready", True)
    check(Profile(documents_ready=True), documents, "met")
    check(Profile(documents_ready=False), documents, "not_met")


# --- robustness and purity --------------------------------------------------------------------


def test_odd_stored_data_is_unknown_not_a_crash():
    # A text value for a numeric kind can only come from bad data; the engine does not raise.
    match = evaluate(Profile(gpa=3.5, gpa_scale=4), req(value=3.0, operator="in"), TODAY)
    assert match.outcome == "unknown" and "cannot be compared" in match.explanation


def test_the_engine_is_deterministic_and_does_not_change_its_input():
    profile = Profile(gpa=4.5, gpa_scale=5, language={"toefl": LanguageResult(score=85)})
    requirement = language(6.5)
    first = evaluate(profile, requirement, TODAY)
    assert evaluate(profile, requirement, TODAY) == first
    assert profile == Profile(gpa=4.5, gpa_scale=5, language={"toefl": LanguageResult(score=85)})


def test_the_engine_does_not_depend_on_the_web_layer_or_the_database():
    package = (
        Path(__file__).resolve().parents[2] / "src" / "backend" / "app" / "domain" / "matching"
    )
    allowed_roots = {"app.domain"}
    banned = {"fastapi", "starlette", "pydantic", "psycopg", "psycopg_pool", "requests", "httpx",
              "sqlalchemy", "os", "socket", "urllib", "subprocess"}  # fmt: skip
    files = sorted(package.glob("*.py"))
    assert len(files) >= 4
    for path in files:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = [node.module]
            for name in names:
                root = name.split(".")[0]
                assert root not in banned, "%s imports %s" % (path.name, name)
                if root == "app":
                    assert name.startswith(tuple(allowed_roots)), "%s imports %s" % (
                        path.name,
                        name,
                    )
