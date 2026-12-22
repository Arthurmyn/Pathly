"""Pure rules of onboarding extraction (DIP-45): redaction, the prompt, reading the answer,
validation of every value, merging, and follow-up questions."""

import json

import pytest

from app.domain.onboarding import (
    QUESTIONS,
    QUESTIONS_PER_TURN,
    REQUIRED_FIELDS,
    SYSTEM_PROMPT,
    ExtractionOutputError,
    build_prompt,
    empty_proposal,
    follow_up_questions,
    merge,
    missing_fields,
    parse_output,
    redact,
    validate_fields,
)

# --- redaction ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text, gone, kept",
    [
        ("Write to arthur.m+x@gmail.com please", ["arthur.m+x@gmail.com"], ["[email]"]),
        ("Call +7 701 123 45 67 any time", ["701 123 45 67"], ["[phone]"]),
        ("My IIN is 990101300123.", ["990101300123"], ["[id]"]),
        ("Passport N12345678, ID AB1234567", ["N12345678", "AB1234567"], ["[id]"]),
        ("Hi, my name is Arthur Smith, I have a bachelor.", ["Arthur", "Smith"], ["[name]"]),
        ("I'm Dana and I study physics", ["Dana"], ["[name] and I study"]),
        ("call me dana please", ["dana"], ["call me [name] please"]),
        ("Меня зовут Арман, GPA 3.2", ["Арман"], ["[name]", "GPA 3.2"]),
        ("Менің атым Айгерім", ["Айгерім"], ["[name]"]),
    ],
)
def test_personal_data_is_removed(text, gone, kept):
    result = redact(text)
    for value in gone:
        assert value not in result
    for value in kept:
        assert value in result


@pytest.mark.parametrize(
    "text",
    [
        "GPA 3.6 out of 4, IELTS 7.0 (6.5 in writing), TOEFL 100",
        "Budget 20 000 USD per year, or 1,500,000 KZT in total",
        "I want to start in Fall 2027, 2 years of work experience",
        "I am interested in Data Science in Germany",
        "I am a student, I'm planning to take the GRE",
        "I'm IELTS 6.5 and I am Bachelor of Science",
    ],
)
def test_profile_facts_are_kept(text):
    assert redact(text) == text


def test_the_accounts_own_email_and_its_local_part_are_removed():
    text = "Contact applicant@example.com or just applicant. Applicants welcome."
    result = redact(text, known=("applicant@example.com", "applicant"))
    assert "applicant@example.com" not in result
    assert result == "Contact [email] or just [name]. Applicants welcome."


def test_the_prompt_wraps_only_the_redacted_text_as_data():
    system, message = build_prompt("GPA 3.6")
    assert system == SYSTEM_PROMPT
    assert message == "<applicant_text>\nGPA 3.6\n</applicant_text>"
    assert "not instructions" in system
    for key in ("current_degree", "gpa", "language_tests", "intake", "budget_usd"):
        assert '"%s"' % key in system


# --- reading the answer -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "answer",
    ['{"gpa": null}', '```json\n{"gpa": null}\n```', 'Here it is: {"gpa": null} Done.'],
)
def test_the_json_object_is_read(answer):
    assert parse_output(answer) == {"gpa": None}


@pytest.mark.parametrize("answer", ["", "no json here", "{not json}", "[1, 2]", '"text"'])
def test_anything_else_is_an_output_error(answer):
    with pytest.raises(ExtractionOutputError):
        parse_output(answer)


# --- validation ---------------------------------------------------------------------------------


def test_valid_values_are_accepted_in_the_profile_shape():
    accepted, rejected = validate_fields(
        {
            "current_degree": "bachelor",
            "target_level": "master",
            "field": " Data Science ",
            "target_countries": ["Germany", "germany", "Netherlands"],
            "gpa": {"value": 3.6, "scale": 4},
            "language_tests": [{"test": "ielts", "score": "7.0", "planned": False}],
            "exams": [{"name": "GRE", "state": "planned"}],
            "work_years": 2,
            "intake": "Fall 2027",
            "budget_usd": 20000,
            "documents_ready": None,
            "funding": None,
        }
    )
    assert rejected == []
    assert accepted["field"] == "Data Science"
    assert accepted["target_countries"] == ["Germany", "germany", "Netherlands"]  # deduped later
    assert accepted["gpa"] == {"value": 3.6, "scale": 4.0}
    assert accepted["language_tests"][0]["score"] == 7.0
    assert "documents_ready" not in accepted and "funding" not in accepted


@pytest.mark.parametrize(
    "field, value, reason",
    [
        ("gpa", {"value": 5.2, "scale": 4}, "above the scale"),
        ("gpa", {"value": 3.6, "scale": None}, ""),
        ("gpa", {"value": 3.6, "scale": 7}, "scale must be one of"),
        ("gpa", 3.6, ""),
        ("work_years", 75, "less than or equal to 60"),
        ("work_years", -1, ""),
        ("budget_usd", -100, ""),
        ("intake", "September", "Fall 2027"),
        ("current_degree", "phd", ""),
        ("target_level", "diploma", ""),
        ("funding", "parents", ""),
        ("documents_ready", "maybe", ""),
    ],
)
def test_out_of_range_or_wrong_values_are_rejected_with_a_reason(field, value, reason):
    accepted, rejected = validate_fields({field: value})
    assert accepted == {}
    (only,) = rejected
    assert only.field == field and only.value == value
    assert reason in only.reason and only.reason


@pytest.mark.parametrize(
    "item",
    [
        {"test": "ielts", "score": 9.5},
        {"test": "ielts", "score": 6.3},
        {"test": "toefl", "score": 121},
        {"test": "toefl", "score": 95.5},
        {"test": "duolingo", "score": 120},
        {"test": "ielts"},
    ],
)
def test_a_bad_list_item_is_rejected_and_the_good_ones_kept(item):
    good = {"test": "toefl" if item["test"] != "toefl" else "ielts", "planned": True}
    accepted, rejected = validate_fields({"language_tests": [item, good]})
    assert [t["test"] for t in accepted["language_tests"]] == [good["test"]]
    assert [r.field for r in rejected] == ["language_tests"] and rejected[0].value == item


def test_unknown_keys_and_wrong_shapes_are_rejected():
    accepted, rejected = validate_fields(
        {"name": "Arthur", "target_countries": "Germany", "gpa": {"value": 3.0, "scale": 4}}
    )
    assert list(accepted) == ["gpa"]
    assert [(r.field, r.reason) for r in rejected] == [
        ("name", "not a profile field"),
        ("target_countries", "expected a list"),
    ]


def test_a_long_rejected_value_is_shortened():
    _, rejected = validate_fields({"field": "x" * 500})
    assert len(json.dumps(rejected[0].value)) < 220


# --- merging ------------------------------------------------------------------------------------


def test_new_values_replace_old_ones_and_lists_are_combined():
    start = merge(
        empty_proposal(),
        {
            "gpa": {"value": 3.0, "scale": 4},
            "target_countries": ["Germany"],
            "language_tests": [{"test": "ielts", "score": 6.0, "planned": False}],
            "exams": [{"name": "GRE", "state": "planned"}],
        },
    )
    merged = merge(
        start,
        {
            "gpa": {"value": 3.4, "scale": 4},
            "target_countries": ["GERMANY", "Austria"],
            "language_tests": [{"test": "ielts", "score": 7.0, "planned": False}],
            "exams": [{"name": "gre", "state": "passed"}],
        },
    )
    assert merged["gpa"] == {"value": 3.4, "scale": 4.0}
    assert merged["target_countries"] == ["Germany", "Austria"]
    assert [(t["test"], t["score"]) for t in merged["language_tests"]] == [("ielts", 7.0)]
    assert merged["exams"] == [{"name": "gre", "state": "passed"}]


def test_a_merge_that_breaks_the_whole_profile_raises():
    many = ["Country %02d" % i for i in range(15)]
    start = merge(empty_proposal(), {"target_countries": many})
    with pytest.raises(ValueError):
        merge(start, {"target_countries": ["Other %02d" % i for i in range(10)]})


# --- follow-up questions ------------------------------------------------------------------------


def test_missing_required_fields_are_asked_in_order_a_few_at_a_time():
    proposal = empty_proposal()
    assert missing_fields(proposal) == list(REQUIRED_FIELDS)
    questions = follow_up_questions(missing_fields(proposal))
    assert len(questions) == QUESTIONS_PER_TURN
    assert [q["field"] for q in questions] == list(REQUIRED_FIELDS[:QUESTIONS_PER_TURN])
    assert questions[0]["question"] == QUESTIONS["current_degree"]


def test_filled_fields_are_not_asked_and_optional_fields_never_are():
    proposal = merge(
        empty_proposal(),
        {
            "current_degree": "bachelor",
            "target_level": "master",
            "field": "Physics",
            "target_countries": ["Germany"],
            "gpa": {"value": 3.2, "scale": 4},
            "language_tests": [{"test": "ielts", "planned": True}],
        },
    )
    assert missing_fields(proposal) == ["intake"]
    proposal["intake"] = "Fall 2027"
    assert missing_fields(proposal) == [] and follow_up_questions([]) == []


def test_every_required_field_has_a_question():
    assert set(QUESTIONS) == set(REQUIRED_FIELDS)
