"""Matching engine: the comparison operators and the value normalisation (DIP-37). No database."""

from datetime import date, datetime

import pytest

from app.domain.matching import (
    Operator,
    OperatorError,
    apply,
    convert_gpa,
    ielts_band_of_toefl,
    toefl_range_of_ielts,
)
from app.domain.matching.normalise import IELTS_BANDS, NormaliseError

# --- operators --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "operator, actual, expected, result",
    [
        # at least: below, on, above the boundary
        ("gte", 2.9, 3.0, False),
        ("gte", 3.0, 3.0, True),
        ("gte", 3.1, 3.0, True),
        ("gte", 3, 3.0, True),
        # at most
        ("lte", 2.9, 3.0, True),
        ("lte", 3.0, 3.0, True),
        ("lte", 3.1, 3.0, False),
        # equals: numbers, text ignoring case and spaces, yes/no, dates
        ("eq", 6.5, 6.5, True),
        ("eq", 6.5, 7.0, False),
        ("eq", 0.1 + 0.2, 0.3, True),  # floating point noise is not a difference
        ("eq", " GRE ", "gre", True),
        ("eq", "GRE", "GMAT", False),
        ("eq", True, True, True),
        ("eq", False, True, False),
        ("eq", date(2027, 1, 15), date(2027, 1, 15), True),
        # one of
        ("in", "bachelor", ["bachelor", "master"], True),
        ("in", "Master ", ["bachelor", "master"], True),
        ("in", "phd", ["bachelor", "master"], False),
        ("in", 3, [1, 2, 3], True),
        ("in", "x", [], False),
        ("in", "bachelor", ["bachelor", 3], True),  # an item of another type is not a match
        # exists: the expected value is not read
        ("exists", "bachelor", None, True),
        ("exists", 0, None, True),  # zero is a value
        ("exists", False, None, True),
        ("exists", None, None, False),
        ("exists", "  ", None, False),
        ("exists", [], None, False),
        ("exists", ["GRE"], None, True),
        # before a date: strictly earlier
        ("before", date(2027, 1, 14), date(2027, 1, 15), True),
        ("before", date(2027, 1, 15), date(2027, 1, 15), False),
        ("before", date(2027, 1, 16), date(2027, 1, 15), False),
        # dates also work with at least and at most
        ("gte", date(2027, 1, 15), date(2027, 1, 15), True),
        ("lte", date(2027, 1, 16), date(2027, 1, 15), False),
    ],
)
def test_operator_results(operator, actual, expected, result):
    assert apply(Operator(operator), actual, expected) is result
    assert apply(operator, actual, expected) is result  # the plain string works too


@pytest.mark.parametrize(
    "actual, expected, eq, in_",
    [
        (["GRE", "IELTS"], "gre", True, None),
        (["GRE"], "GMAT", False, None),
        ([], "GRE", False, None),
        (["GRE"], ["GMAT", "GRE"], None, True),
        (["GRE"], ["GMAT", "SAT"], None, False),
    ],
)
def test_a_collection_equals_means_contains_and_in_means_contains_any(actual, expected, eq, in_):
    if eq is not None:
        assert apply("eq", actual, expected) is eq
    if in_ is not None:
        assert apply("in", actual, expected) is in_


@pytest.mark.parametrize(
    "operator, actual, expected",
    [
        ("gte", "3.0", 3.0),  # text against a number
        ("gte", 3.0, "3.0"),
        ("gte", True, 1),  # yes/no is not a number
        ("eq", True, 1),
        ("eq", 3.0, "3.0"),
        ("lte", "a", "b"),  # text is not ordered
        ("before", 3, 4),  # only dates
        ("before", date(2027, 1, 1), "2027-02-01"),
        ("gte", date(2027, 1, 1), 5),
        ("in", "a", "abc"),  # 'in' needs a list
        ("in", ["a"], "abc"),
        ("gte", ["a"], 3),  # collections only with eq and in
        ("eq", None, 3),  # no value
        ("gte", None, 3),
        ("ne", 1, 1),  # unknown operator
    ],
)
def test_values_that_cannot_be_compared_raise(operator, actual, expected):
    with pytest.raises(OperatorError):
        apply(operator, actual, expected)


def test_a_datetime_is_not_mixed_with_a_date_silently():
    # datetime is a subclass of date; comparing it with a date raises TypeError in Python.
    with pytest.raises((OperatorError, TypeError)):
        apply("before", datetime(2027, 1, 1), date(2027, 1, 2))


def test_operator_phrases_for_explanations():
    assert [op.phrase for op in Operator] == [
        "at least",
        "at most",
        "equal to",
        "one of",
        "present",
        "before",
    ]


# --- GPA conversion ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "gpa, scale, expected",
    [
        (3.5, 4, 3.5),  # already on the 4.0 scale: unchanged
        (5, 5, 4.0),
        (4.5, 5, 3.6),
        (4, 5, 3.2),
        (3, 5, 2.4),
        (10, 10, 4.0),
        (8.5, 10, 3.4),
        (7.5, 10, 3.0),
        (85, 100, 3.4),
        (0, 5, 0.0),
        (1.0, 3, 1.33),  # rounded half up to two decimals
        (2.5, 4.5, 2.22),
        (2.125, 4, 2.125),  # scale 4 is not rounded: it is not converted
    ],
)
def test_gpa_conversion_is_linear_and_rounded_to_two_decimals(gpa, scale, expected):
    assert convert_gpa(gpa, scale) == expected


def test_gpa_conversion_rounds_half_up():
    # 3.125 / 5 * 4 = 2.5 exactly; 4.0625 / 5 * 4 = 3.25; 4.0 * 0.28125/... use a true half:
    assert convert_gpa(3.4375, 5) == 2.75  # 2.75 exactly
    assert convert_gpa(1.0, 8) == 0.5
    assert convert_gpa(2.0, 7) == 1.14  # 1.142857...
    assert convert_gpa(1.0, 32) == 0.13  # 0.125 rounds up, not to even


@pytest.mark.parametrize("gpa, scale", [(5.1, 5), (-0.1, 5), (3.0, 0), (3.0, -4), (3.0, None)])
def test_gpa_conversion_refuses_values_outside_the_scale(gpa, scale):
    with pytest.raises(NormaliseError):
        convert_gpa(gpa, scale)


# --- IELTS and TOEFL --------------------------------------------------------------------------


def test_the_concordance_table_is_ordered_and_has_no_gaps():
    bands = [b for b, _, _ in IELTS_BANDS]
    assert bands == sorted(bands, reverse=True)
    for (_, low, _), (_, _, next_high) in zip(IELTS_BANDS, IELTS_BANDS[1:]):
        assert low == next_high + 1  # each range starts right after the one below it
    assert all(low <= high for _, low, high in IELTS_BANDS)


@pytest.mark.parametrize(
    "band, expected",
    [(9.0, (118, 120)), (7.0, (94, 101)), (6.5, (79, 93)), (6.0, (60, 78)), (5.0, (35, 45)),
     (4.5, None), (6.25, None), (9.5, None)],
)  # fmt: skip
def test_toefl_range_of_an_ielts_band(band, expected):
    assert toefl_range_of_ielts(band) == expected


@pytest.mark.parametrize(
    "score, expected",
    [(120, 9.0), (118, 9.0), (117, 8.5), (94, 7.0), (101, 7.0), (93, 6.5), (79, 6.5),
     (78, 6.0), (35, 5.0), (34, None), (0, None), (121, None)],
)  # fmt: skip
def test_ielts_band_of_a_toefl_score(score, expected):
    assert ielts_band_of_toefl(score) == expected
