"""Database constraints on users, profiles, applications, eligibility results and roadmaps (DIP-25)."""

from datetime import date

import pytest
from psycopg import errors
from psycopg.types.json import Jsonb

from helpers import add_snapshot


def rejects(conn, error, action):
    """The statement fails with `error`; a savepoint keeps the test's transaction usable."""
    with pytest.raises(error), conn.transaction():
        action()


def _one(conn, query, params=()):
    return conn.execute(query, params).fetchone()


def _count(conn, table):
    return _one(conn, "SELECT count(*) AS n FROM %s" % table)["n"]


def add_user(conn, email="applicant@example.com", role="applicant"):
    return _one(
        conn, "INSERT INTO users (email, role) VALUES (%s, %s) RETURNING id", (email, role)
    )["id"]


def add_task(conn, roadmap, **changes):
    row = {
        "title": "Take IELTS",
        "reason": "IELTS 6.5 is required.",
        "type": "action",
        "offset_days": 120,
        "due_date": None,
        "asap": False,
    }
    row.update(changes)
    return _one(
        conn,
        "INSERT INTO roadmap_tasks (roadmap_id, title, reason, type, offset_days, due_date, asap) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (
            roadmap,
            row["title"],
            row["reason"],
            row["type"],
            row["offset_days"],
            row["due_date"],
            row["asap"],
        ),
    )["id"]


def add_dependency(conn, roadmap, task, depends_on):
    conn.execute(
        "INSERT INTO roadmap_task_dependencies (roadmap_id, task_id, depends_on_id) "
        "VALUES (%s, %s, %s)",
        (roadmap, task, depends_on),
    )


@pytest.fixture
def ids(conn):
    """An applicant with an application to a programme that has one verified requirement,
    a verified deadline and a roadmap."""
    university = _one(
        conn,
        "INSERT INTO universities (name, country) VALUES ('Example University', 'Kazakhstan') "
        "RETURNING id",
    )["id"]
    programme = _one(
        conn,
        "INSERT INTO programmes "
        "(university_id, slug, name, level, field, language, format, official_url) "
        "VALUES (%s, 'example-msc-data-science', 'MSc Data Science', 'master', 'Data science', "
        "'English', 'on_campus', 'https://example.edu/msc-ds') RETURNING id",
        (university,),
    )["id"]
    source = _one(
        conn,
        "INSERT INTO sources (url, title, tier) "
        "VALUES ('https://example.edu/msc-ds/requirements', 'Official requirements', 1) "
        "RETURNING id",
    )["id"]
    requirement = _one(
        conn,
        "INSERT INTO requirements "
        "(programme_id, source_id, kind, label, operator, value, pathway, status, verified_at, "
        "snapshot_id) VALUES (%s, %s, 'gpa_min', 'Minimum GPA', 'gte', %s, 'Standard entry', "
        "'verified', '2026-09-12', %s) RETURNING id",
        (programme, source, Jsonb(3.0), add_snapshot(conn, source)),
    )["id"]
    deadline = _one(
        conn,
        "INSERT INTO deadlines "
        "(programme_id, source_id, kind, label, operator, due_date, pathway, status, verified_at) "
        "VALUES (%s, %s, 'application', 'Application deadline', 'lte', '2027-01-15', "
        "'Standard entry', 'verified', '2026-09-14') RETURNING id",
        (programme, source),
    )["id"]
    user = add_user(conn)
    application = _one(
        conn,
        "INSERT INTO applications (user_id, programme_id) VALUES (%s, %s) RETURNING id",
        (user, programme),
    )["id"]
    roadmap = _one(
        conn,
        "INSERT INTO roadmaps (application_id, deadline_id, generated_on) "
        "VALUES (%s, %s, '2026-12-08') RETURNING id",
        (application, deadline),
    )["id"]
    return {
        "programme": programme,
        "requirement": requirement,
        "deadline": deadline,
        "user": user,
        "application": application,
        "roadmap": roadmap,
    }


# --- users ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("role", ["applicant", "administrator"])
def test_both_roles_are_accepted(conn, role):
    add_user(conn, "someone@example.com", role)


@pytest.mark.parametrize(
    "email, role",
    [
        ("someone@example.com", "mentor"),
        ("someone@example.com", None),
        ("Someone@Example.com", "applicant"),
        ("not-an-email", "applicant"),
        ("", "applicant"),
        (None, "applicant"),
    ],
    ids=[
        "unknown-role",
        "no-role",
        "upper-case-email",
        "malformed-email",
        "empty-email",
        "no-email",
    ],
)
def test_invalid_users_are_rejected(conn, email, role):
    error = errors.NotNullViolation if None in (email, role) else errors.CheckViolation
    rejects(conn, error, lambda: add_user(conn, email, role))


def test_an_email_belongs_to_one_user(conn):
    add_user(conn, "someone@example.com")
    rejects(conn, errors.UniqueViolation, lambda: add_user(conn, "someone@example.com"))


# --- applicant profiles --------------------------------------------------------------------------


def test_an_empty_profile_is_accepted_with_defaults(conn, ids):
    conn.execute("INSERT INTO applicant_profiles (user_id) VALUES (%s)", (ids["user"],))
    row = _one(conn, "SELECT * FROM applicant_profiles WHERE user_id = %s", (ids["user"],))
    assert row["target_countries"] == []
    assert row["language_tests"] == {}
    assert row["exams"] == []
    assert row["gpa"] is None


def test_a_full_profile_is_accepted(conn, ids):
    conn.execute(
        "INSERT INTO applicant_profiles (user_id, current_degree, field, target_level, "
        "target_countries, gpa, gpa_scale, language_tests, exams, work_years, work_field, "
        "funding, documents_ready) VALUES (%s, 'bachelor', 'Computer science', 'master', "
        "ARRAY['Kazakhstan', 'Germany'], 3.45, 4, %s, %s, 2.5, 'related', 'scholarship', false)",
        (
            ids["user"],
            Jsonb({"ielts": {"score": 6.5, "sections": {"writing": 6.0}}}),
            Jsonb([{"name": "GRE", "state": "planned"}]),
        ),
    )


@pytest.mark.parametrize(
    "column, value",
    [
        ("current_degree", "phd"),
        ("field", "  "),
        ("target_level", "diploma"),
        ("gpa", 4.5),
        ("gpa", -0.1),
        ("language_tests", Jsonb([])),
        ("exams", Jsonb({})),
        ("work_years", -1),
        ("work_field", "unrelated"),
        ("funding", "loan"),
    ],
)
def test_invalid_profile_values_are_rejected(conn, ids, column, value):
    rejects(
        conn,
        errors.CheckViolation,
        lambda: conn.execute(
            "INSERT INTO applicant_profiles (user_id, %s) VALUES (%%s, %%s)" % column,
            (ids["user"], value),
        ),
    )


def test_a_user_has_at_most_one_profile(conn, ids):
    conn.execute("INSERT INTO applicant_profiles (user_id) VALUES (%s)", (ids["user"],))
    rejects(
        conn,
        errors.UniqueViolation,
        lambda: conn.execute(
            "INSERT INTO applicant_profiles (user_id) VALUES (%s)", (ids["user"],)
        ),
    )


def test_a_profile_needs_an_existing_user(conn):
    rejects(
        conn,
        errors.ForeignKeyViolation,
        lambda: conn.execute("INSERT INTO applicant_profiles (user_id) VALUES (-1)"),
    )


# --- applications --------------------------------------------------------------------------------


def test_a_programme_is_chosen_once_per_user(conn, ids):
    rejects(
        conn,
        errors.UniqueViolation,
        lambda: conn.execute(
            "INSERT INTO applications (user_id, programme_id) VALUES (%s, %s)",
            (ids["user"], ids["programme"]),
        ),
    )


def test_a_programme_with_applications_cannot_be_deleted(conn, ids):
    rejects(
        conn,
        errors.ForeignKeyViolation,
        lambda: conn.execute("DELETE FROM programmes WHERE id = %s", (ids["programme"],)),
    )


def test_deleting_a_user_removes_their_data(conn, ids):
    conn.execute("INSERT INTO applicant_profiles (user_id) VALUES (%s)", (ids["user"],))
    conn.execute(
        "INSERT INTO eligibility_results "
        "(application_id, requirement_id, outcome, status, explanation, evaluated_on) "
        "VALUES (%s, %s, 'met', 'verified', 'GPA 3.5 is at least 3.0.', '2026-12-08')",
        (ids["application"], ids["requirement"]),
    )
    first = add_task(conn, ids["roadmap"])
    second = add_task(conn, ids["roadmap"], title="Submit", type="submit", offset_days=3)
    add_dependency(conn, ids["roadmap"], second, first)

    conn.execute("DELETE FROM users WHERE id = %s", (ids["user"],))

    for table in (
        "applicant_profiles",
        "applications",
        "eligibility_results",
        "roadmaps",
        "roadmap_tasks",
        "roadmap_task_dependencies",
    ):
        assert _count(conn, table) == 0, table


# --- eligibility results -------------------------------------------------------------------------


def result(conn, ids, outcome, status, explanation="Explained by the rule."):
    conn.execute(
        "INSERT INTO eligibility_results "
        "(application_id, requirement_id, outcome, status, explanation, evaluated_on) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (ids["application"], ids["requirement"], outcome, status, explanation, date(2026, 12, 8)),
    )


@pytest.mark.parametrize(
    "outcome, status",
    [
        ("met", "verified"),
        ("not_met", "verified"),
        ("pending", "verified"),
        ("unknown", "verified"),
        ("unknown", "unverified"),
        ("unknown", "stale"),
        ("unknown", "missing"),
        ("unknown", "conflict"),
    ],
)
def test_valid_results_are_accepted(conn, ids, outcome, status):
    result(conn, ids, outcome, status)


@pytest.mark.parametrize(
    "outcome, status, explanation",
    [
        ("met", "unverified", "x"),
        ("not_met", "stale", "x"),
        ("pending", "conflict", "x"),
        ("meets", "verified", "x"),
        ("met", "outdated", "x"),
        ("met", "verified", "  "),
    ],
    ids=[
        "met-unverified",
        "not-met-stale",
        "pending-conflict",
        "unknown-outcome",
        "unknown-status",
        "empty-explanation",
    ],
)
def test_invalid_results_are_rejected(conn, ids, outcome, status, explanation):
    rejects(conn, errors.CheckViolation, lambda: result(conn, ids, outcome, status, explanation))


def test_one_result_per_requirement_and_application(conn, ids):
    result(conn, ids, "met", "verified")
    rejects(conn, errors.UniqueViolation, lambda: result(conn, ids, "not_met", "verified"))


# --- roadmaps ------------------------------------------------------------------------------------


def test_an_application_has_one_current_roadmap_and_unique_versions(conn, ids):
    # Version 1 is current (DIP-41); a second current one, or a second version 1, is refused.
    rejects(
        conn,
        errors.UniqueViolation,
        lambda: conn.execute(
            "INSERT INTO roadmaps (application_id, generated_on, version) "
            "VALUES (%s, '2026-12-09', 2)",
            (ids["application"],),
        ),
    )
    rejects(
        conn,
        errors.UniqueViolation,
        lambda: conn.execute(
            "INSERT INTO roadmaps (application_id, generated_on, is_current) "
            "VALUES (%s, '2026-12-09', false)",
            (ids["application"],),
        ),
    )


def test_a_roadmap_without_a_verified_deadline_is_accepted(conn, ids):
    conn.execute("DELETE FROM roadmaps WHERE id = %s", (ids["roadmap"],))
    conn.execute(
        "INSERT INTO roadmaps (application_id, generated_on) VALUES (%s, '2026-12-08')",
        (ids["application"],),
    )


def test_deleting_the_deadline_keeps_the_roadmap(conn, ids):
    conn.execute("DELETE FROM deadlines WHERE id = %s", (ids["deadline"],))
    row = _one(conn, "SELECT deadline_id FROM roadmaps WHERE id = %s", (ids["roadmap"],))
    assert row["deadline_id"] is None


# --- roadmap tasks -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"due_date": date(2026, 9, 17)},
        {"due_date": date(2026, 12, 8), "asap": True},
        {"type": "verify", "offset_days": 365},
        {"type": "submit", "offset_days": 0},
    ],
    ids=["undated", "dated", "asap", "verify", "submit"],
)
def test_valid_tasks_are_accepted(conn, ids, changes):
    add_task(conn, ids["roadmap"], **changes)


@pytest.mark.parametrize(
    "changes",
    [
        {"asap": True},
        {"offset_days": -1},
        {"type": "remind"},
        {"title": " "},
        {"reason": ""},
    ],
    ids=["asap-without-date", "negative-offset", "unknown-type", "empty-title", "empty-reason"],
)
def test_invalid_tasks_are_rejected(conn, ids, changes):
    rejects(conn, errors.CheckViolation, lambda: add_task(conn, ids["roadmap"], **changes))


def test_deleting_the_gap_requirement_keeps_the_task(conn, ids):
    task = add_task(conn, ids["roadmap"])
    conn.execute(
        "UPDATE roadmap_tasks SET gap_requirement_id = %s WHERE id = %s",
        (ids["requirement"], task),
    )
    conn.execute("DELETE FROM requirements WHERE id = %s", (ids["requirement"],))
    row = _one(conn, "SELECT gap_requirement_id FROM roadmap_tasks WHERE id = %s", (task,))
    assert row["gap_requirement_id"] is None


def test_a_task_can_depend_on_several_tasks(conn, ids):
    register = add_task(conn, ids["roadmap"], title="Register for IELTS", offset_days=150)
    take = add_task(conn, ids["roadmap"], title="Take IELTS", offset_days=120)
    submit = add_task(conn, ids["roadmap"], title="Submit", type="submit", offset_days=3)
    add_dependency(conn, ids["roadmap"], take, register)
    add_dependency(conn, ids["roadmap"], submit, register)
    add_dependency(conn, ids["roadmap"], submit, take)
    assert _count(conn, "roadmap_task_dependencies") == 3


def test_a_task_cannot_depend_on_itself(conn, ids):
    task = add_task(conn, ids["roadmap"])
    rejects(conn, errors.CheckViolation, lambda: add_dependency(conn, ids["roadmap"], task, task))


def test_a_dependency_is_recorded_once(conn, ids):
    first = add_task(conn, ids["roadmap"])
    second = add_task(conn, ids["roadmap"], title="Submit", type="submit", offset_days=3)
    add_dependency(conn, ids["roadmap"], second, first)
    rejects(
        conn, errors.UniqueViolation, lambda: add_dependency(conn, ids["roadmap"], second, first)
    )


def test_a_task_cannot_depend_on_a_task_of_another_roadmap(conn, ids):
    other_user = add_user(conn, "other@example.com")
    other_application = _one(
        conn,
        "INSERT INTO applications (user_id, programme_id) VALUES (%s, %s) RETURNING id",
        (other_user, ids["programme"]),
    )["id"]
    other_roadmap = _one(
        conn,
        "INSERT INTO roadmaps (application_id, generated_on) VALUES (%s, '2026-12-08') "
        "RETURNING id",
        (other_application,),
    )["id"]
    mine = add_task(conn, ids["roadmap"])
    theirs = add_task(conn, other_roadmap)
    rejects(
        conn,
        errors.ForeignKeyViolation,
        lambda: add_dependency(conn, ids["roadmap"], mine, theirs),
    )
    rejects(
        conn,
        errors.ForeignKeyViolation,
        lambda: add_dependency(conn, other_roadmap, mine, theirs),
    )


def test_deleting_a_task_removes_its_dependencies(conn, ids):
    first = add_task(conn, ids["roadmap"])
    second = add_task(conn, ids["roadmap"], title="Submit", type="submit", offset_days=3)
    add_dependency(conn, ids["roadmap"], second, first)
    conn.execute("DELETE FROM roadmap_tasks WHERE id = %s", (first,))
    assert _count(conn, "roadmap_task_dependencies") == 0


def test_password_hash_is_optional_in_the_schema(conn):
    # Added by DIP-27. The application always sets it; the database allows accounts without one.
    add_user(conn, "nopassword@example.com")
    assert _one(conn, "SELECT password_hash FROM users")["password_hash"] is None


# --- application status and checklist ticks (DIP-42) ---------------------------------------------


def test_a_new_application_is_shortlisted(conn, ids):
    row = _one(
        conn, "SELECT status, status_changed_at FROM applications WHERE id = %s",
        (ids["application"],),
    )
    assert row["status"] == "shortlisted" and row["status_changed_at"] is not None


def test_an_unknown_application_status_is_rejected(conn, ids):
    rejects(
        conn,
        errors.CheckViolation,
        lambda: conn.execute(
            "UPDATE applications SET status = 'bogus' WHERE id = %s", (ids["application"],)
        ),
    )


def tick(conn, application, key):
    conn.execute(
        "INSERT INTO application_checklist_ticks (application_id, item_key) VALUES (%s, %s)",
        (application, key),
    )


@pytest.mark.parametrize("key", ["req-1", "req-12345", "doc-cv", "doc-motivation-letter"])
def test_valid_checklist_keys_are_accepted(conn, ids, key):
    tick(conn, ids["application"], key)


@pytest.mark.parametrize("key", ["", "req-", "req-x", "doc-", "doc-CV", "doc--cv", "cv", "req-1 "])
def test_invalid_checklist_keys_are_rejected(conn, ids, key):
    rejects(conn, errors.CheckViolation, lambda: tick(conn, ids["application"], key))


def test_an_item_is_ticked_once_and_ticks_go_with_their_application(conn, ids):
    tick(conn, ids["application"], "doc-cv")
    rejects(conn, errors.UniqueViolation, lambda: tick(conn, ids["application"], "doc-cv"))
    rejects(conn, errors.ForeignKeyViolation, lambda: tick(conn, -1, "doc-cv"))
    conn.execute("DELETE FROM applications WHERE id = %s", (ids["application"],))
    assert _count(conn, "application_checklist_ticks") == 0
