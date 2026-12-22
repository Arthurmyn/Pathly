"""Reminder rules (DIP-43): intervals, catch-up, de-duplication, the e-mail text."""

from datetime import date, timedelta

import pytest

from app.domain.reminders import (
    DEADLINE,
    TASK,
    Item,
    compose,
    due_reminders,
    parse_offsets,
    reached_offset,
)

DUE = date(2027, 1, 15)


def item(key="deadline-1", kind=DEADLINE, due=DUE):
    return Item(kind, key, "Apply", due, "Source: https://example.edu")


def test_offsets_are_parsed_sorted_and_deduplicated():
    assert parse_offsets("7, 3,1,3") == (1, 3, 7)
    assert parse_offsets("0") == (0,)


@pytest.mark.parametrize("text", ["", " , ", "a", "-1", "1.5", "3;7"])
def test_bad_offsets_are_refused(text):
    with pytest.raises(ValueError):
        parse_offsets(text)


@pytest.mark.parametrize(
    "days_before, expected",
    [(8, None), (7, 7), (6, 7), (4, 7), (3, 3), (2, 3), (1, 1), (0, 1), (-1, None)],
)
def test_the_reminder_is_due_on_the_configured_day_and_after_until_the_date(days_before, expected):
    assert reached_offset(DUE, DUE - timedelta(days=days_before), (1, 3, 7)) == expected


def test_a_late_start_sends_only_the_most_urgent_reminder():
    reminders = due_reminders([item()], DUE - timedelta(days=2), (1, 3, 7), set())
    assert [(r.offset_days, r.days_left) for r in reminders] == [(3, 2)]


def test_a_sent_reminder_is_not_due_again_but_the_next_interval_is():
    sent = {("deadline-1", DUE, 7)}
    assert due_reminders([item()], DUE - timedelta(days=7), (1, 3, 7), sent) == []
    assert due_reminders([item()], DUE - timedelta(days=6), (1, 3, 7), sent) == []
    assert len(due_reminders([item()], DUE - timedelta(days=3), (1, 3, 7), sent)) == 1


def test_a_moved_date_starts_the_reminders_again():
    sent = {("deadline-1", DUE, 7)}
    moved = item(due=DUE + timedelta(days=10))
    assert len(due_reminders([moved], DUE + timedelta(days=3), (7,), sent)) == 1


def test_reminders_are_sorted_by_date_then_kind():
    later = item("task-b", TASK, DUE + timedelta(days=1))
    sooner = item("task-a", TASK, DUE)
    both = due_reminders([later, sooner], DUE - timedelta(days=1), (7,), set())
    assert [r.item.key for r in both] == ["task-a", "task-b"]


def test_the_email_names_the_programme_the_date_and_the_source():
    reminders = due_reminders([item(), item("task-x", TASK)], DUE - timedelta(days=3), (3,), set())
    subject, body = compose("MSc Data Science", reminders)
    assert "in 3 days" in subject and "Apply" in subject
    assert "MSc Data Science" in body and "2027-01-15" in body and "https://example.edu" in body
    assert "does not submit applications" in body


@pytest.mark.parametrize("days, text", [(0, "today"), (1, "tomorrow"), (5, "in 5 days")])
def test_wording_of_the_remaining_time(days, text):
    reminders = due_reminders([item()], DUE - timedelta(days=days), (7,), set())
    assert text in compose("P", reminders)[0]
