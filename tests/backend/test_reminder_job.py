"""E-mail reminders (DIP-43): produced at the configured interval, none for unverified dates.
The mail service is a stub that records messages."""

from datetime import date, timedelta

import pytest

from app.jobs import reminders
from app.services import roadmaps
from app.services.email import ConsoleEmailSender, SmtpEmailSender, sender_from_env
from stub_email import StubEmailSender

DEADLINE = date(2027, 2, 1)
CREATED = date(2026, 12, 10)  # the day the roadmap is generated
OFFSETS = (1, 3, 7)


def _one(conn, query, params=()):
    return conn.execute(query, params).fetchone()


def add_user(conn, email="applicant@example.com", role="applicant"):
    return _one(
        conn, "INSERT INTO users (email, role) VALUES (%s, %s) RETURNING id", (email, role)
    )["id"]


@pytest.fixture
def world(conn):
    user = add_user(conn)
    university = _one(
        conn,
        "INSERT INTO universities (name, country) VALUES ('Example University', 'Kazakhstan') "
        "RETURNING id",
    )["id"]
    programme = _one(
        conn,
        "INSERT INTO programmes (university_id, slug, name, level, field, language, format, "
        "official_url) VALUES (%s, 'msc-ds', 'MSc Data Science', 'master', 'Data', 'English', "
        "'on_campus', 'https://example.edu/msc') RETURNING id",
        (university,),
    )["id"]
    source = _one(
        conn,
        "INSERT INTO sources (url, title, tier) VALUES ('https://example.edu/admissions', "
        "'Admissions', 1) RETURNING id",
    )["id"]
    application = _one(
        conn,
        "INSERT INTO applications (user_id, programme_id, status) VALUES (%s, %s, 'preparing') "
        "RETURNING id",
        (user, programme),
    )["id"]
    return {"user": user, "programme": programme, "source": source, "application": application}


def add_deadline(conn, world, due=DEADLINE, status="verified", operator="lte", kind="application"):
    verified = status in ("verified", "stale")
    return _one(
        conn,
        "INSERT INTO deadlines (programme_id, source_id, kind, label, operator, due_date, "
        "pathway, status, verified_at, valid_until, conflict_note) "
        "VALUES (%s, %s, %s, 'Application deadline', %s, %s, 'Standard entry', %s, %s, %s, %s) "
        "RETURNING id",
        (
            world["programme"],
            world["source"],
            kind,
            operator,
            due,
            status,
            date(2026, 12, 1) if verified else None,
            due + timedelta(days=30) if verified else None,
            "Two pages disagree" if status == "conflict" else None,
        ),
    )["id"]


def make_roadmap(conn, world, today=CREATED):
    roadmaps.recompute(conn, world["application"], world["user"], world["programme"], today)


def run(conn, day, sender=None, offsets=OFFSETS, **kwargs):
    sender = sender or StubEmailSender()
    report = reminders.run(conn, day, sender, offsets, **kwargs)
    return report, sender.sent


def before(days):
    return DEADLINE - timedelta(days=days)


# --- the configured interval ------------------------------------------------------------------


def test_a_deadline_reminder_is_produced_on_the_configured_day_and_not_a_day_earlier(conn, world):
    add_deadline(conn, world)
    _, early = run(conn, before(8))
    assert early == []
    report, sent = run(conn, before(7))
    assert len(sent) == 1 and report.emails_sent == 1
    mail = sent[0]
    assert mail.to == "applicant@example.com"
    assert "Application deadline" in mail.body and "2027-02-01" in mail.body
    assert "https://example.edu/admissions" in mail.body and "Verified on 2026-12-01" in mail.body
    assert "MSc Data Science" in mail.body
    row = _one(conn, "SELECT * FROM reminders WHERE subject_key LIKE 'deadline-%%'")
    assert (row["kind"], row["offset_days"], row["due_date"]) == ("deadline", 7, DEADLINE)


def test_each_configured_interval_gives_one_reminder(conn, world):
    add_deadline(conn, world)
    days = {}
    for left in (9, 8, 7, 6, 5, 4, 3, 2, 1, 0):
        days[left] = len(run(conn, before(left))[1])
    fired = [d for d, n in days.items() if n]
    assert fired == [7, 3, 1]


def test_the_intervals_are_configurable(conn, world):
    add_deadline(conn, world)
    assert run(conn, before(15), offsets=(14, 2))[1] == []
    assert len(run(conn, before(14), offsets=(14, 2))[1]) == 1
    assert len(run(conn, before(2), offsets=(14, 2))[1]) == 1


def test_running_the_job_twice_on_one_day_sends_nothing_the_second_time(conn, world):
    add_deadline(conn, world)
    assert len(run(conn, before(7))[1]) == 1
    report, sent = run(conn, before(7))
    assert sent == [] and report.reminders_sent == 0


def test_a_missed_day_is_sent_late_but_only_the_most_urgent_interval(conn, world):
    add_deadline(conn, world)
    sent = run(conn, before(2))[1]
    assert len(sent) == 1
    offsets = [r["offset_days"] for r in conn.execute("SELECT offset_days FROM reminders")]
    assert 3 in offsets and 7 not in offsets


def test_nothing_is_sent_after_the_date(conn, world):
    add_deadline(conn, world)
    assert run(conn, DEADLINE + timedelta(days=1))[1] == []


def test_task_reminders_use_the_roadmap_dates(conn, world):
    add_deadline(conn, world)
    make_roadmap(conn, world)
    due = _one(conn, "SELECT due_date FROM roadmap_tasks WHERE key = 'doc-cv'")["due_date"]
    assert due == DEADLINE - timedelta(days=45)
    sent = run(conn, due - timedelta(days=7))[1]
    assert len(sent) == 1
    assert "Update your CV" in sent[0].body and due.isoformat() in sent[0].body
    row = _one(conn, "SELECT * FROM reminders WHERE subject_key = 'task-doc-cv'")
    assert (row["kind"], row["offset_days"]) == ("task", 7)


def test_one_email_per_application_lists_everything_due(conn, world):
    add_deadline(conn, world)
    make_roadmap(conn, world)
    # doc-cv and doc-motivation are both dated 45 days before the deadline.
    sent = run(conn, DEADLINE - timedelta(days=52))[1]
    assert len(sent) == 1
    assert "Update your CV" in sent[0].body and "Write the motivation letter" in sent[0].body


# --- none for unverified dates ----------------------------------------------------------------


@pytest.mark.parametrize("status", ["unverified", "conflict", "stale"])
def test_no_reminder_for_a_deadline_that_is_not_verified(conn, world, status):
    add_deadline(conn, world, status=status)
    for left in (7, 3, 1):
        assert run(conn, before(left))[1] == []
    assert _one(conn, "SELECT count(*) AS n FROM reminders")["n"] == 0


def test_no_reminder_for_a_missing_deadline(conn, world):
    _one(
        conn,
        "INSERT INTO deadlines (programme_id, source_id, kind, label, operator, due_date, "
        "pathway, status) VALUES (%s, %s, 'application', 'Deadline', 'lte', NULL, 'Standard "
        "entry', 'missing') RETURNING id",
        (world["programme"], world["source"]),
    )
    assert run(conn, before(7))[1] == []


def test_a_verified_record_past_its_validity_is_not_a_fact_today(conn, world):
    deadline = add_deadline(conn, world)
    conn.execute("UPDATE deadlines SET valid_until = %s WHERE id = %s", (before(8), deadline))
    assert run(conn, before(7))[1] == []  # last valid day was yesterday
    conn.execute("UPDATE deadlines SET valid_until = %s WHERE id = %s", (before(7), deadline))
    assert len(run(conn, before(7))[1]) == 1  # the last valid day itself still counts


def test_no_task_reminder_without_a_verified_deadline(conn, world):
    add_deadline(conn, world, status="unverified")
    make_roadmap(conn, world)
    dates = conn.execute("SELECT due_date FROM roadmap_tasks").fetchall()
    assert dates and all(r["due_date"] is None for r in dates)  # every task is "to verify"
    for day in (CREATED, CREATED + timedelta(days=40), before(7), before(1)):
        assert run(conn, day)[1] == []


def test_task_reminders_stop_when_the_deadline_the_roadmap_came_from_expires(conn, world):
    deadline = add_deadline(conn, world)
    make_roadmap(conn, world)
    due = _one(conn, "SELECT due_date FROM roadmap_tasks WHERE key = 'doc-cv'")["due_date"]
    conn.execute("UPDATE deadlines SET status = 'stale' WHERE id = %s", (deadline,))
    assert run(conn, due - timedelta(days=7))[1] == []


def test_no_reminder_for_a_deadline_that_is_not_a_due_date(conn, world):
    add_deadline(conn, world, operator="gte")  # "applications open on"
    assert run(conn, before(7))[1] == []


# --- who and what is skipped ------------------------------------------------------------------


@pytest.mark.parametrize("status", ["submitted", "accepted", "rejected", "withdrawn", "enrolled"])
def test_no_reminder_for_a_finished_application(conn, world, status):
    add_deadline(conn, world)
    conn.execute("UPDATE applications SET status = %s", (status,))
    assert run(conn, before(7))[1] == []


def test_a_shortlisted_application_is_reminded_about_deadlines(conn, world):
    add_deadline(conn, world)
    conn.execute("UPDATE applications SET status = 'shortlisted'")
    assert len(run(conn, before(7))[1]) == 1


def test_a_done_task_is_not_reminded(conn, world):
    add_deadline(conn, world)
    make_roadmap(conn, world)
    due = _one(conn, "SELECT due_date FROM roadmap_tasks WHERE key = 'doc-cv'")["due_date"]
    conn.execute("UPDATE roadmap_tasks SET done = true WHERE key IN ('doc-cv', 'doc-motivation')")
    assert run(conn, due - timedelta(days=7))[1] == []


def test_only_the_current_roadmap_version_is_used(conn, world):
    add_deadline(conn, world)
    make_roadmap(conn, world)
    conn.execute("UPDATE roadmaps SET is_current = false")
    assert run(conn, DEADLINE - timedelta(days=52))[1] == []


def test_an_administrator_account_gets_nothing(conn, world):
    add_deadline(conn, world)
    conn.execute("UPDATE users SET role = 'administrator'")
    assert run(conn, before(7))[1] == []


def test_each_applicant_gets_their_own_email(conn, world):
    add_deadline(conn, world)
    other = add_user(conn, "other@example.com")
    conn.execute(
        "INSERT INTO applications (user_id, programme_id, status) VALUES (%s, %s, 'preparing')",
        (other, world["programme"]),
    )
    sent = run(conn, before(7))[1]
    assert sorted(m.to for m in sent) == ["applicant@example.com", "other@example.com"]


# --- failures and the dry run -----------------------------------------------------------------


def test_a_failed_send_records_nothing_and_is_retried_by_the_next_run(conn, world):
    add_deadline(conn, world)
    report, sent = run(conn, before(7), StubEmailSender(fail=True))
    assert sent == [] and report.failed == [world["application"]]
    assert _one(conn, "SELECT count(*) AS n FROM reminders")["n"] == 0
    assert len(run(conn, before(6))[1]) == 1  # the next day the 7-day reminder goes out


def test_a_dry_run_sends_and_records_nothing_but_reports(conn, world):
    add_deadline(conn, world)
    report, sent = run(conn, before(7), dry_run=True)
    assert sent == [] and report.emails_sent == 1 and report.reminders_sent >= 1
    assert _one(conn, "SELECT count(*) AS n FROM reminders")["n"] == 0


def test_a_moved_deadline_is_reminded_again(conn, world):
    deadline = add_deadline(conn, world)
    assert len(run(conn, before(7))[1]) == 1
    conn.execute(
        "UPDATE deadlines SET due_date = %s, valid_until = %s WHERE id = %s",
        (DEADLINE + timedelta(days=14), DEADLINE + timedelta(days=60), deadline),
    )
    assert run(conn, before(7))[1] == []  # 21 days before the new date: too early
    assert len(run(conn, before(-7))[1]) == 1  # 7 days before the new date


# --- the e-mail service -----------------------------------------------------------------------


def test_the_default_sender_is_the_console_one_and_smtp_needs_a_host():
    assert isinstance(sender_from_env({}), ConsoleEmailSender)
    smtp = sender_from_env({"EMAIL_BACKEND": "smtp", "SMTP_HOST": "mail.example.com"})
    assert isinstance(smtp, SmtpEmailSender)
    with pytest.raises(ValueError):
        sender_from_env({"EMAIL_BACKEND": "smtp"})
    with pytest.raises(ValueError):
        sender_from_env({"EMAIL_BACKEND": "carrier-pigeon"})


def test_the_stub_and_the_real_senders_share_one_interface():
    for sender in (StubEmailSender(), ConsoleEmailSender()):
        assert callable(sender.send)


def test_the_command_line_refuses_bad_settings_before_touching_the_database(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://nowhere.invalid/none")
    assert reminders.main(["--offsets", "7,x"]) == 2
    monkeypatch.setenv("EMAIL_BACKEND", "smtp")  # no SMTP_HOST
    assert reminders.main([]) == 2
    monkeypatch.delenv("DATABASE_URL")
    assert reminders.main([]) == 2
