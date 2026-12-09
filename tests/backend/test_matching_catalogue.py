"""Matching engine test catalogue (DIP-38): cases T1 to T15, boundaries and properties.

The catalogue is described in docs/evaluation.md, section 9.5. Each case ID appears in the test
name so it can be referred to from the thesis. No database: the engine is pure Python.

The property tests do not use a property-testing library. They check every combination of a
fixed grid and then a few thousand random profiles from a seeded generator, so a failure is
reproducible from the seed.
"""

import itertools
import random
from datetime import date, timedelta

import pytest

from app.domain.eligibility import SECTIONS, Exam, LanguageResult, Profile
from app.domain.matching import evaluate
from app.domain.records import (
    REQUIREMENT_KINDS,
    REQUIREMENT_OPERATORS,
    DataStatus,
    Requirement,
    Source,
)

TODAY = date(2026, 12, 10)
TIER1 = Source("https://example.edu/admissions", "Official admissions page", 1)
TIER2 = Source("https://example.edu/news", "University news post", 2)
TIER3 = Source("https://forum.example/thread", "Applicant forum", 3)
OUTCOMES = {"met", "not_met", "pending", "unknown"}
SEED = 38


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
        "conflict_note": "The faculty page says 6.0, the admissions page 6.5."
        if status == "conflict"
        else None,
        "test": "ielts" if kind == "language_min" else None,
    }
    row.update(changes)
    return Requirement(**row)


def sections(**scores):
    return {s: scores.get(s, 7.0) for s in SECTIONS}


def run(profile, requirement, today=TODAY):
    match = evaluate(profile, requirement, today)
    assert match.outcome in OUTCOMES, match
    assert match.explanation.strip(), match
    return match


# --- the catalogue: T1 to T15 -----------------------------------------------------------------


def test_t1_gpa_above_the_minimum_is_met():
    match = run(Profile(gpa=3.5, gpa_scale=4), req("gpa_min", 3.0))
    assert match.outcome == "met"
    assert match.status is DataStatus.VERIFIED
    assert match.actual == 3.5 and match.normalisation is None
    assert "3.5" in match.explanation and "3" in match.explanation


def test_t2_gpa_below_the_minimum_is_not_met():
    match = run(Profile(gpa=2.8, gpa_scale=4), req("gpa_min", 3.0))
    assert match.outcome == "not_met"
    assert "2.8 is below the required 3" in match.explanation


def test_t3_gpa_on_a_5_point_scale_is_converted_and_the_conversion_is_named():
    match = run(Profile(gpa=4.2, gpa_scale=5), req("gpa_min", 3.0))
    assert match.outcome == "met"
    assert match.actual == 3.36
    assert "converted from 4.2 on a 5-point scale" in match.normalisation
    assert match.normalisation in match.explanation


def test_t4_ielts_overall_enough_but_one_section_below_the_minimum_is_not_met():
    profile = Profile(language={"ielts": LanguageResult(score=6.5, sections=sections(writing=5.5))})
    match = run(profile, req("language_min", 6.5, section_min=6.0))
    assert match.outcome == "not_met"
    assert "writing (5.5)" in match.explanation


def test_t5_toefl_is_accepted_for_an_ielts_requirement_through_the_concordance_table():
    profile = Profile(language={"toefl": LanguageResult(score=95)})
    match = run(profile, req("language_min", 7.0))
    assert match.outcome == "met"
    assert match.normalisation == "TOEFL 95 is IELTS 7 on the equivalence table"


def test_t6_a_planned_language_test_without_a_score_is_pending():
    profile = Profile(language={"ielts": LanguageResult(planned=True)})
    assert run(profile, req("language_min", 6.5)).outcome == "pending"


def test_t7_a_planned_exam_is_pending():
    profile = Profile(exams=[Exam("GRE", "planned")])
    match = run(profile, req("exam_required", "GRE"))
    assert match.outcome == "pending"
    assert "planned" in match.explanation


def test_t8_a_degree_from_the_accepted_list_is_met():
    match = run(Profile(current_degree="bachelor"), req("degree_required", ["bachelor", "master"]))
    assert match.outcome == "met"


def test_t9_work_outside_a_related_field_does_not_count():
    profile = Profile(work_years=3, work_field="other")
    match = run(profile, req("work_experience_min", 2))
    assert match.outcome == "not_met"
    assert match.actual == 0
    assert "not counted" in match.explanation


def test_t10_a_requirement_backed_only_by_a_tier_2_source_is_unknown():
    match = run(Profile(gpa=4.0, gpa_scale=4), req("gpa_min", 3.0, source=TIER2))
    assert match.outcome == "unknown"
    assert match.status is DataStatus.UNVERIFIED
    assert match.actual is None


def test_t11_an_expired_requirement_is_unknown_and_says_when_it_expired():
    requirement = req("gpa_min", 3.0, valid_until=date(2026, 11, 30))
    match = run(Profile(gpa=4.0, gpa_scale=4), requirement)
    assert match.outcome == "unknown"
    assert match.status is DataStatus.STALE
    assert "30 November 2026" in match.explanation


def test_t12_a_conflicting_requirement_is_unknown_and_shows_the_conflict():
    match = run(Profile(gpa=4.0, gpa_scale=4), req("gpa_min", 3.0, status="conflict"))
    assert match.outcome == "unknown"
    assert match.status is DataStatus.CONFLICT
    assert match.explanation == "The faculty page says 6.0, the admissions page 6.5."


def test_t13_a_requirement_with_no_stored_value_is_unknown():
    match = run(Profile(gpa=4.0, gpa_scale=4), req("gpa_min", status="missing"))
    assert match.outcome == "unknown"
    assert match.status is DataStatus.MISSING


def test_t14_a_profile_without_the_value_is_unknown_and_says_what_to_enter():
    match = run(Profile(), req("gpa_min", 3.0))
    assert match.outcome == "unknown"
    assert match.status is DataStatus.VERIFIED
    assert "GPA is not in your profile" in match.explanation


@pytest.mark.parametrize(
    "requirement",
    [
        req("gpa_min", "high"),
        req("gpa_min", ["3.0"]),
        req("gpa_min", True),
        req("work_experience_min", {"years": 2}),
        req("language_min", "B2"),
        req("language_min", 6.5, section_min="six"),
    ],
    ids=["text", "list", "yes-no", "object", "language-text", "section-text"],
)
def test_t15_a_stored_value_of_the_wrong_type_is_unknown_not_a_crash(requirement):
    profile = Profile(
        gpa=3.5, gpa_scale=4, work_years=5, work_field="same",
        language={"ielts": LanguageResult(score=7.0, sections=sections())},
    )  # fmt: skip
    match = run(profile, requirement)
    assert match.outcome == "unknown"
    assert "cannot be compared" in match.explanation


# --- boundaries --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "gpa, scale, outcome",
    [
        (3.0, 4, "met"),  # exactly the minimum
        (2.99, 4, "not_met"),  # one hundredth below
        (3.75, 5, "met"),  # 3.75 / 5 * 4 = 3.00
        (3.74, 5, "not_met"),  # 2.99
        (7.5, 10, "met"),  # 3.00
        (0, 4, "not_met"),  # the bottom of the scale
        (4, 4, "met"),  # the top of the scale
    ],
)
def test_gpa_at_the_minimum(gpa, scale, outcome):
    assert run(Profile(gpa=gpa, gpa_scale=scale), req("gpa_min", 3.0)).outcome == outcome


@pytest.mark.parametrize("gpa, scale", [(4.01, 4), (-0.1, 4), (3.0, 0)])
def test_gpa_outside_its_scale_is_unknown(gpa, scale):
    assert run(Profile(gpa=gpa, gpa_scale=scale), req("gpa_min", 3.0)).outcome == "unknown"


@pytest.mark.parametrize(
    "gpa, outcome",
    [(3.5, "met"), (3.51, "not_met")],  # "at most 3.5", inclusive
)
def test_gpa_at_an_upper_limit(gpa, outcome):
    requirement = req("gpa_min", 3.5, operator="lte")
    assert run(Profile(gpa=gpa, gpa_scale=4), requirement).outcome == outcome


@pytest.mark.parametrize(
    "offset, status",
    [(-1, DataStatus.VERIFIED), (0, DataStatus.VERIFIED), (1, DataStatus.STALE)],
)
def test_the_last_valid_day_is_inclusive(offset, status):
    valid_until = date(2027, 3, 1)
    match = run(Profile(gpa=4.0, gpa_scale=4), req(valid_until=valid_until),
                today=valid_until + timedelta(days=offset))  # fmt: skip
    assert match.status is status
    assert match.outcome == ("met" if status is DataStatus.VERIFIED else "unknown")


@pytest.mark.parametrize("score, outcome", [(6.5, "met"), (6.0, "not_met")])
def test_ielts_overall_at_the_minimum(score, outcome):
    profile = Profile(language={"ielts": LanguageResult(score=score)})
    assert run(profile, req("language_min", 6.5)).outcome == outcome


@pytest.mark.parametrize("writing, outcome", [(6.0, "met"), (5.5, "not_met")])
def test_an_ielts_section_at_the_section_minimum(writing, outcome):
    profile = Profile(
        language={"ielts": LanguageResult(score=7.0, sections=sections(writing=writing))}
    )
    assert run(profile, req("language_min", 6.5, section_min=6.0)).outcome == outcome


@pytest.mark.parametrize("toefl, outcome", [(94, "met"), (93, "not_met")])
def test_toefl_at_the_lowest_score_of_the_required_ielts_band(toefl, outcome):
    # IELTS 7.0 is TOEFL 94 to 101 on the table.
    profile = Profile(language={"toefl": LanguageResult(score=toefl)})
    assert run(profile, req("language_min", 7.0)).outcome == outcome


@pytest.mark.parametrize(
    "required, outcome",
    [(79, "met"), (93, "unknown"), (94, "not_met")],  # IELTS 6.5 is TOEFL 79 to 93
)
def test_ielts_against_a_toefl_requirement_at_the_edges_of_its_range(required, outcome):
    profile = Profile(language={"ielts": LanguageResult(score=6.5)})
    match = run(profile, req("language_min", required, test="toefl"))
    assert match.outcome == outcome


@pytest.mark.parametrize("toefl", [121, 101.5])
def test_a_toefl_score_that_is_not_on_the_table_is_unknown(toefl):
    # The profile API accepts only whole scores from 0 to 120; the engine still must not crash.
    profile = Profile(language={"toefl": LanguageResult(score=toefl)})
    assert run(profile, req("language_min", 7.0)).outcome == "unknown"


@pytest.mark.parametrize("years, outcome", [(2, "met"), (1.9, "not_met")])
def test_work_experience_at_the_minimum(years, outcome):
    profile = Profile(work_years=years, work_field="related")
    assert run(profile, req("work_experience_min", 2)).outcome == outcome


# --- properties --------------------------------------------------------------------------------

# Every way a record can fail to be Verified on TODAY. The last four are stored as Verified.
NOT_VERIFIED = {
    "unverified": {"status": "unverified"},
    "stale": {"status": "stale"},
    "missing": {"status": "missing"},
    "conflict": {"status": "conflict"},
    "verified-tier-2": {"source": TIER2},
    "verified-tier-3": {"source": TIER3},
    "verified-no-source": {"source": None},
    "verified-expired": {"valid_until": TODAY - timedelta(days=1)},
}

# Stored values per kind: the usual one and some odd ones a bad import could leave behind.
VALUES = {
    "gpa_min": [3.0, 0, 4.0, "high", [3.0]],
    "language_min": [6.5, 9.0, 79, "B2"],
    "degree_required": [["bachelor", "master"], "bachelor", "phd", []],
    "exam_required": ["GRE", ["GRE", "GMAT"], "ENT"],
    "work_experience_min": [2, 0, "two"],
    "documents_ready": [True, False],
}


def _strong_profile():
    """A profile that meets every requirement in VALUES that can be met at all."""
    return Profile(
        current_degree="bachelor", gpa=4.0, gpa_scale=4,
        language={"ielts": LanguageResult(score=9.0, sections=sections(
                      listening=9.0, reading=9.0, writing=9.0, speaking=9.0)),
                  "toefl": LanguageResult(score=120)},
        exams=[Exam("GRE", "passed"), Exam("GMAT", "passed"), Exam("ENT", "passed")],
        work_years=10, work_field="same", documents_ready=True,
    )  # fmt: skip


PROFILES = {
    "empty": Profile(),
    "strong": _strong_profile(),
    "weak": Profile(
        current_degree="high_school",
        gpa=1.0,
        gpa_scale=4,
        language={"ielts": LanguageResult(score=4.0)},
        work_years=0,
        work_field="other",
        documents_ready=False,
    ),
    "planned": Profile(
        language={"ielts": LanguageResult(planned=True)}, exams=[Exam("GRE", "planned")]
    ),
}


def _requirements(changes):
    for kind in sorted(REQUIREMENT_KINDS):
        for operator, value in itertools.product(sorted(REQUIREMENT_OPERATORS), VALUES[kind]):
            for test in ("ielts", "toefl") if kind == "language_min" else (None,):
                for section_min in (None, 6.0) if kind == "language_min" else (None,):
                    yield req(kind, value, operator=operator, test=test,
                              section_min=section_min, **changes)  # fmt: skip


@pytest.mark.parametrize("variant", sorted(NOT_VERIFIED))
def test_no_combination_of_not_verified_data_is_met(variant):
    checked = 0
    for requirement, (name, profile) in itertools.product(
        _requirements(NOT_VERIFIED[variant]), PROFILES.items()
    ):
        match = evaluate(profile, requirement, TODAY)
        assert match.outcome == "unknown", (variant, name, requirement, match)
        assert match.status is not DataStatus.VERIFIED
        assert match.actual is None  # the profile is not read for a record that is not usable
        checked += 1
    assert checked > 300


def _random_profile(rng):
    def maybe(value):
        return value if rng.random() < 0.8 else None

    scale = rng.choice([4, 5, 10, 100])
    language = {}
    for test, top in (("ielts", 9), ("toefl", 120)):
        if rng.random() < 0.6:
            score = maybe(round(rng.uniform(0, top) * 2) / 2)
            parts = {s: round(rng.uniform(4, 9) * 2) / 2 for s in SECTIONS if rng.random() < 0.8}
            language[test] = LanguageResult(score=score, planned=rng.random() < 0.3,
                                            sections=parts if test == "ielts" else {})  # fmt: skip
    return Profile(
        current_degree=maybe(rng.choice(["high_school", "bachelor", "master"])),
        gpa=maybe(round(rng.uniform(-0.5, scale + 0.5), 2)),
        gpa_scale=maybe(scale),
        language=language,
        exams=[
            Exam(n, rng.choice(["passed", "planned"]))
            for n in ("GRE", "GMAT", "ENT")
            if rng.random() < 0.4
        ],
        work_years=maybe(rng.choice([0, 0.5, 1, 2, 3, 10])),
        work_field=maybe(rng.choice(["same", "related", "other"])),
        documents_ready=maybe(rng.choice([True, False])),
    )


def _random_requirement(rng, changes):
    kind = rng.choice(sorted(REQUIREMENT_KINDS))
    return req(
        kind, rng.choice(VALUES[kind]), operator=rng.choice(sorted(REQUIREMENT_OPERATORS)),
        test=rng.choice(["ielts", "toefl"]) if kind == "language_min" else None,
        section_min=rng.choice([None, 5.5, 6.0, 7.0]) if kind == "language_min" else None,
        **changes,
    )  # fmt: skip


def test_random_profiles_never_meet_a_record_that_is_not_verified():
    rng = random.Random(SEED)
    for _ in range(3000):
        variant = rng.choice(sorted(NOT_VERIFIED))
        profile = _random_profile(rng)
        requirement = _random_requirement(rng, NOT_VERIFIED[variant])
        match = evaluate(profile, requirement, TODAY)
        assert match.outcome == "unknown", (SEED, variant, profile, requirement, match)


def test_random_inputs_on_verified_records_never_crash_and_give_a_known_outcome():
    rng = random.Random(SEED + 1)
    seen = set()
    for _ in range(3000):
        profile, requirement = _random_profile(rng), _random_requirement(rng, {})
        match = run(profile, requirement)
        assert match.status is DataStatus.VERIFIED
        if match.outcome == "met":
            assert match.actual is not None or requirement.kind == "documents_ready"
        seen.add(match.outcome)
    assert seen == OUTCOMES  # the generator reaches every outcome


def test_a_higher_gpa_never_turns_met_into_not_met():
    rng = random.Random(SEED + 2)
    for _ in range(1000):
        scale = rng.choice([4, 5, 10, 100])
        low, high = sorted(round(rng.uniform(0, scale), 2) for _ in range(2))
        requirement = req("gpa_min", round(rng.uniform(1, 4), 2))
        before = evaluate(Profile(gpa=low, gpa_scale=scale), requirement, TODAY).outcome
        after = evaluate(Profile(gpa=high, gpa_scale=scale), requirement, TODAY).outcome
        assert not (before == "met" and after != "met"), (scale, low, high, requirement)


def test_a_higher_language_score_never_turns_met_into_not_met():
    rng = random.Random(SEED + 3)
    for _ in range(1000):
        test = rng.choice(["ielts", "toefl"])
        # Valid scores only, as the profile API accepts them: IELTS in half bands, TOEFL whole.
        if test == "ielts":
            low, high = sorted(rng.randint(0, 18) / 2 for _ in range(2))
        else:
            low, high = sorted(rng.randint(0, 120) for _ in range(2))
        requirement = req("language_min", rng.choice([6.0, 6.5, 7.0, 80, 94]),
                          test=rng.choice(["ielts", "toefl"]))  # fmt: skip
        outcomes = [
            evaluate(Profile(language={test: LanguageResult(score=s)}), requirement, TODAY).outcome
            for s in (low, high)
        ]
        assert not (outcomes[0] == "met" and outcomes[1] != "met"), (test, low, high, requirement)


def test_the_outcome_does_not_depend_on_the_day_inside_the_validity_window():
    requirement = req("gpa_min", 3.0, verified_at=date(2026, 9, 1), valid_until=date(2027, 3, 1))
    profile = Profile(gpa=3.2, gpa_scale=4)
    days = [date(2026, 9, 1) + timedelta(days=n) for n in range(0, 182, 7)]
    assert {evaluate(profile, requirement, day).outcome for day in days} == {"met"}
