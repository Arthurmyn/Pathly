"""GET and PUT /reminder-settings, and the reminder job honouring them (DIP-65)."""

from datetime import date, timedelta

from app.jobs import reminders
# ruff: noqa: E501, F811
from test_eligibility_endpoint import _one, client, me, user, world  # noqa: F401  (fixtures)
from stub_email import StubEmailSender

DEADLINE = date(2027, 2, 1)


def test_without_saved_settings_the_defaults_are_returned(client, me):
    body = client.get("/reminder-settings", headers=me[1]).json()
    assert body["saved"] is False and body["email_enabled"] is True
    assert body["offsets_days"] == [7, 3, 1]


def test_settings_are_saved_sorted_and_read_back(client, me):
    put = client.put("/reminder-settings", headers=me[1], json={"email_enabled": False, "offsets_days": [1, 30, 7, 7]})
    assert put.status_code == 200
    assert put.json()["offsets_days"] == [30, 7, 1] and put.json()["saved"] is True
    again = client.get("/reminder-settings", headers=me[1]).json()
    assert again["email_enabled"] is False and again["offsets_days"] == [30, 7, 1]


def test_settings_are_validated(client, me):
    for body in (
        {"email_enabled": True, "offsets_days": []},
        {"email_enabled": True, "offsets_days": [-1]},
        {"email_enabled": True, "offsets_days": [400]},
        {"email_enabled": True},
        {"email_enabled": True, "offsets_days": [3], "extra": 1},
    ):
        assert client.put("/reminder-settings", headers=me[1], json=body).status_code == 422


def test_settings_belong_to_one_applicant(client, conn, me):
    other = user(conn, "other@example.com")
    client.put("/reminder-settings", headers=me[1], json={"email_enabled": False, "offsets_days": [2]})
    assert client.get("/reminder-settings", headers=other[1]).json()["saved"] is False


def test_the_endpoint_needs_an_applicant(client, conn):
    assert client.get("/reminder-settings").status_code == 401
    admin = user(conn, "admin@example.com", role="administrator")
    assert client.get("/reminder-settings", headers=admin[1]).status_code == 403


def _deadline(conn, world):
    conn.execute(
        "INSERT INTO deadlines (programme_id, source_id, kind, label, operator, due_date, pathway, "
        "status, verified_at, valid_until) VALUES (%s, %s, 'application', 'Apply by', 'lte', %s, "
        "'Standard entry', 'verified', %s, %s)",
        (world["programme"], world["tier1"], DEADLINE, date(2026, 12, 1), DEADLINE + timedelta(days=30)),
    )


def test_the_job_skips_an_applicant_who_switched_reminders_off(client, conn, me, world):
    _deadline(conn, world)
    client.put("/reminder-settings", headers=me[1], json={"email_enabled": False, "offsets_days": [7]})
    sender = StubEmailSender()
    reminders.run(conn, DEADLINE - timedelta(days=7), sender, (7,))
    assert sender.sent == []


def test_the_job_uses_the_applicants_own_intervals(client, conn, me, world):
    _deadline(conn, world)
    client.put("/reminder-settings", headers=me[1], json={"email_enabled": True, "offsets_days": [5]})
    sender = StubEmailSender()
    reminders.run(conn, DEADLINE - timedelta(days=7), sender, (7,))  # the job's own interval: not theirs
    assert sender.sent == []
    reminders.run(conn, DEADLINE - timedelta(days=5), sender, (7,))
    assert len(sender.sent) == 1
