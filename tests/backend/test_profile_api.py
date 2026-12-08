"""Applicant profile API (DIP-36): GET and PUT /profile, 422 at the boundary, recomputation."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from psycopg import errors
from psycopg.types.json import Jsonb

from app.config import get_settings
from app.db import get_conn
from app.dependencies import get_today
from app.main import app
from helpers import add_snapshot
from test_auth import make_settings, register

TODAY = date(2026, 12, 10)

FULL = {
    "current_degree": "bachelor",
    "target_level": "master",
    "field": "Computer science",
    "target_countries": ["Kazakhstan", "Germany"],
    "gpa": {"value": 3.5, "scale": 4},
    "language_tests": [
        {
            "test": "ielts",
            "score": 7.0,
            "planned": False,
            "sections": {"listening": 7.5, "reading": 7.0, "writing": 6.5, "speaking": 7.0},
        },
        {"test": "toefl", "planned": True},
    ],
    "exams": [{"name": "GRE", "state": "planned"}],
    "work_years": 2.5,
    "work_field": "related",
    "funding": "scholarship",
    "documents_ready": False,
    "intake": "Fall 2027",
    "budget_usd": 20000,
}


def _one(conn, query, params=()):
    return conn.execute(query, params).fetchone()


@pytest.fixture
def client(conn):
    conn.execute("SELECT 1")  # transaction blocks inside become savepoints; the test rolls back
    app.dependency_overrides[get_conn] = lambda: conn
    app.dependency_overrides[get_settings] = lambda: make_settings()
    app.dependency_overrides[get_today] = lambda: TODAY
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def signed_in(client, conn, email):
    token = register(client, email).json()["access_token"]
    user = _one(conn, "SELECT id FROM users WHERE email = %s", (email,))["id"]
    return user, {"Authorization": "Bearer " + token}


@pytest.fixture
def applicant(client, conn):
    return signed_in(client, conn, "applicant@example.com")


# --- GET and PUT ---------------------------------------------------------------------------------


def test_a_new_applicant_gets_an_empty_profile(client, applicant):
    _, auth = applicant
    response = client.get("/profile", headers=auth)
    assert response.status_code == 200
    body = response.json()
    assert body["updated_at"] is None
    assert body["gpa"] is None and body["language_tests"] == [] and body["target_countries"] == []


def test_a_saved_profile_is_returned_as_saved(client, applicant):
    _, auth = applicant
    saved = client.put("/profile", json=FULL, headers=auth)
    assert saved.status_code == 200, saved.text
    read = client.get("/profile", headers=auth).json()
    assert read == saved.json()
    assert read["updated_at"] is not None
    expected = dict(FULL)
    expected["language_tests"] = [
        FULL["language_tests"][0],
        {"test": "toefl", "score": None, "planned": True, "sections": None},
    ]
    assert {k: v for k, v in read.items() if k != "updated_at"} == expected


def test_put_replaces_the_whole_profile(client, applicant):
    _, auth = applicant
    client.put("/profile", json=FULL, headers=auth)
    response = client.put("/profile", json={"gpa": {"value": 85, "scale": 100}}, headers=auth)
    body = response.json()
    assert body["gpa"] == {"value": 85.0, "scale": 100.0}
    assert body["current_degree"] is None and body["language_tests"] == [] and body["exams"] == []


def test_profiles_are_per_applicant(client, conn, applicant):
    _, auth = applicant
    _, other = signed_in(client, conn, "other@example.com")
    client.put("/profile", json=FULL, headers=auth)
    assert client.get("/profile", headers=other).json()["updated_at"] is None


def test_countries_are_trimmed_and_deduplicated(client, applicant):
    _, auth = applicant
    body = {"target_countries": [" Germany ", "germany", "Kazakhstan"]}
    response = client.put("/profile", json=body, headers=auth)
    assert response.json()["target_countries"] == ["Germany", "Kazakhstan"]


# --- 422 at the boundary -------------------------------------------------------------------------


def _with(**changes):
    body = dict(FULL)
    body.update(changes)
    return body


def _ielts(**changes):
    test = {"test": "ielts", "score": 7.0, "planned": False}
    test.update(changes)
    return [test]


def _toefl(**changes):
    test = {"test": "toefl", "score": 100, "planned": False}
    test.update(changes)
    return [test]


INVALID = {
    "gpa-above-scale": _with(gpa={"value": 4.5, "scale": 4}),
    "gpa-negative": _with(gpa={"value": -1, "scale": 4}),
    "gpa-unknown-scale": _with(gpa={"value": 3, "scale": 3}),
    "gpa-without-scale": _with(gpa={"value": 3.5}),
    "gpa-as-number": _with(gpa=3.5),
    "ielts-above-9": _with(language_tests=_ielts(score=9.5)),
    "ielts-not-half-step": _with(language_tests=_ielts(score=6.3)),
    "ielts-section-above-9": _with(language_tests=_ielts(sections={"writing": 10})),
    "toefl-above-120": _with(language_tests=_toefl(score=121)),
    "toefl-not-whole": _with(language_tests=_toefl(score=100.5)),
    "toefl-section-above-30": _with(language_tests=_toefl(sections={"reading": 31})),
    "unknown-test": _with(language_tests=[{"test": "duolingo", "score": 120}]),
    "test-without-score-or-plan": _with(language_tests=[{"test": "ielts"}]),
    "sections-without-score": _with(
        language_tests=[{"test": "ielts", "planned": True, "sections": {"writing": 6}}]
    ),
    "same-test-twice": _with(language_tests=_ielts() + _ielts(score=6.5)),
    "unknown-degree": _with(current_degree="phd"),
    "unknown-level": _with(target_level="diploma"),
    "blank-field": _with(field="   "),
    "short-country": _with(target_countries=["X"]),
    "intake-season": _with(intake="Autumn 2027"),
    "intake-year": _with(intake="Fall 27"),
    "budget-negative": _with(budget_usd=-1),
    "budget-not-whole": _with(budget_usd=100.5),
    "work-years-above-60": _with(work_years=61),
    "work-years-hundredths": _with(work_years=1.25),
    "unknown-work-field": _with(work_field="unrelated"),
    "same-exam-twice": _with(exams=[{"name": "GRE", "state": "passed"}] * 2),
    "unknown-exam-state": _with(exams=[{"name": "GRE", "state": "booked"}]),
    "unknown-key": _with(citizenship="Kazakhstan"),
}


@pytest.mark.parametrize("body", list(INVALID.values()), ids=list(INVALID))
def test_invalid_values_return_422_and_change_nothing(client, conn, applicant, body):
    user, auth = applicant
    client.put("/profile", json=FULL, headers=auth)
    before = client.get("/profile", headers=auth).json()

    response = client.put("/profile", json=body, headers=auth)

    assert response.status_code == 422
    assert all("input" not in error for error in response.json()["detail"])  # not echoed
    assert client.get("/profile", headers=auth).json() == before


@pytest.mark.parametrize(
    "gpa",
    [
        {"value": 0, "scale": 4},
        {"value": 4, "scale": 4},
        {"value": 4.3, "scale": 4.3},
        {"value": 100, "scale": 100},
        {"value": 18.5, "scale": 20},
    ],
)
def test_boundary_gpa_values_are_accepted(client, applicant, gpa):
    _, auth = applicant
    assert client.put("/profile", json={"gpa": gpa}, headers=auth).status_code == 200


# --- recomputation of eligibility ----------------------------------------------------------------


@pytest.fixture
def applications(conn, applicant):
    """Two applications of the applicant and one of another user, with stored requirements."""
    user, _ = applicant
    university = _one(
        conn, "INSERT INTO universities (name, country) VALUES ('U', 'Kazakhstan') RETURNING id"
    )["id"]
    source = _one(
        conn,
        "INSERT INTO sources (url, title, tier) VALUES ('https://example.edu/a', 'A', 1) "
        "RETURNING id",
    )["id"]
    snapshot = add_snapshot(conn, source)
    other = _one(
        conn, "INSERT INTO users (email, role) VALUES ('x@example.com', 'applicant') RETURNING id"
    )["id"]
    ids = {"requirements": {}}
    for slug in ("ms-ds", "ms-cs"):
        programme = _one(
            conn,
            "INSERT INTO programmes (university_id, slug, name, level, field, language, format, "
            "official_url) VALUES (%s, %s, %s, 'master', 'CS', 'English', 'online', "
            "'https://example.edu/' || %s) RETURNING id",
            (university, slug, slug, slug),
        )["id"]
        ids["requirements"][slug] = {
            "gpa": _one(
                conn,
                "INSERT INTO requirements (programme_id, source_id, kind, label, operator, value, "
                "pathway, status, verified_at, valid_until, snapshot_id) VALUES (%s, %s, "
                "'gpa_min', 'GPA', 'gte', %s, 'Standard', 'verified', '2026-09-01', "
                "'2027-03-01', %s) RETURNING id",
                (programme, source, Jsonb(3.0), snapshot),
            )["id"],
            "language": _one(
                conn,
                "INSERT INTO requirements (programme_id, source_id, kind, label, operator, value, "
                "test, pathway, status) VALUES (%s, %s, 'language_min', 'IELTS', 'gte', %s, "
                "'ielts', 'Standard', 'unverified') RETURNING id",
                (programme, source, Jsonb(6.5)),
            )["id"],
        }
        ids[slug] = _one(
            conn,
            "INSERT INTO applications (user_id, programme_id) VALUES (%s, %s) RETURNING id",
            (user, programme),
        )["id"]
    ids["other"] = _one(
        conn,
        "INSERT INTO applications (user_id, programme_id) VALUES (%s, %s) RETURNING id",
        (other, programme),
    )["id"]
    return ids


def results(conn, application):
    rows = conn.execute(
        "SELECT requirement_id, outcome, status, explanation, evaluated_on "
        "FROM eligibility_results WHERE application_id = %s ORDER BY requirement_id",
        (application,),
    ).fetchall()
    return {row["requirement_id"]: row for row in rows}


def test_saving_the_profile_recomputes_every_application(client, conn, applicant, applications):
    _, auth = applicant
    assert (
        client.put("/profile", json={"gpa": {"value": 3.5, "scale": 4}}, headers=auth).status_code
        == 200
    )

    for slug in ("ms-ds", "ms-cs"):
        stored = results(conn, applications[slug])
        gpa = stored[applications["requirements"][slug]["gpa"]]
        language = stored[applications["requirements"][slug]["language"]]
        assert (gpa["outcome"], gpa["status"], gpa["evaluated_on"]) == ("met", "verified", TODAY)
        assert gpa["explanation"] == "Your GPA 3.5 is at least 3."
        assert (language["outcome"], language["status"]) == ("unknown", "unverified")
    assert results(conn, applications["other"]) == {}


def test_a_profile_change_changes_the_stored_outcome(client, conn, applicant, applications):
    _, auth = applicant
    gpa_requirement = applications["requirements"]["ms-ds"]["gpa"]

    client.put("/profile", json={"gpa": {"value": 3.5, "scale": 4}}, headers=auth)
    assert results(conn, applications["ms-ds"])[gpa_requirement]["outcome"] == "met"

    client.put("/profile", json={"gpa": {"value": 2.5, "scale": 4}}, headers=auth)
    assert results(conn, applications["ms-ds"])[gpa_requirement]["outcome"] == "not_met"

    client.put("/profile", json={"gpa": {"value": 85, "scale": 100}}, headers=auth)
    stored = results(conn, applications["ms-ds"])[gpa_requirement]
    assert stored["outcome"] == "unknown"
    assert "not converted automatically" in stored["explanation"]

    client.put("/profile", json={}, headers=auth)
    assert results(conn, applications["ms-ds"])[gpa_requirement]["outcome"] == "unknown"
    count = _one(conn, "SELECT count(*) AS n FROM eligibility_results")["n"]
    assert count == 4  # replaced in place: two requirements for each of two applications


def test_an_invalid_profile_does_not_recompute(client, conn, applicant, applications):
    _, auth = applicant
    client.put("/profile", json={"gpa": {"value": 3.5, "scale": 4}}, headers=auth)
    before = results(conn, applications["ms-ds"])
    assert (
        client.put("/profile", json={"gpa": {"value": 5, "scale": 4}}, headers=auth).status_code
        == 422
    )
    assert results(conn, applications["ms-ds"]) == before


# --- database constraints added for the API ------------------------------------------------------


@pytest.mark.parametrize(
    "gpa, scale",
    [(3.5, None), (None, 4), (4.5, 4), (3, 3)],
    ids=["value-without-scale", "scale-without-value", "above-scale", "unknown-scale"],
)
def test_the_database_keeps_gpa_on_its_scale(conn, applicant, gpa, scale):
    user, _ = applicant
    with pytest.raises(errors.CheckViolation), conn.transaction():
        conn.execute(
            "INSERT INTO applicant_profiles (user_id, gpa, gpa_scale) VALUES (%s, %s, %s)",
            (user, gpa, scale),
        )
