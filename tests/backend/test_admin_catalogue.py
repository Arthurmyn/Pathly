"""Administrator API for universities, sources, programmes, requirements and deadlines (DIP-34)."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.db import get_conn
from app.main import app
from app.routers.admin import get_today
from app.security import create_access_token
from helpers import add_snapshot
from test_auth import SECRET, make_settings

TODAY = date(2026, 12, 10)
NOTE = "Faculty page says 6.0, admissions guide says 6.5."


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


def _user(conn, email, role):
    row = conn.execute(
        "INSERT INTO users (email, role) VALUES (%s, %s) RETURNING id", (email, role)
    ).fetchone()
    return row["id"]


def _headers(user_id, role):
    return {"Authorization": "Bearer " + create_access_token(user_id, role, SECRET, 30)}


@pytest.fixture
def admin_id(conn):
    return _user(conn, "admin@example.com", "administrator")


@pytest.fixture
def admin(admin_id):
    return _headers(admin_id, "administrator")


@pytest.fixture
def applicant(conn):
    return _headers(_user(conn, "applicant@example.com", "applicant"), "applicant")


def count(conn, table):
    return conn.execute("SELECT count(*) AS n FROM " + table).fetchone()["n"]


# --- builders: every record is created through the API ----------------------------------------

UNIVERSITY = {
    "name": "Example University",
    "country": "Kazakhstan",
    "website_url": "https://example.edu",
}
SOURCE = {"url": "https://example.edu/admissions", "title": "Admissions page", "tier": 1}


def make(client, admin, path, body, expected=201):
    response = client.post(path, json=body, headers=admin)
    assert response.status_code == expected, response.text
    return response.json()


def make_university(client, admin, **changes):
    return make(client, admin, "/admin/universities", dict(UNIVERSITY, **changes))


def make_source(client, admin, **changes):
    return make(client, admin, "/admin/sources", dict(SOURCE, **changes))


def programme_body(university_id, **changes):
    body = {
        "university_id": university_id,
        "slug": "example-msc-data-science",
        "name": "MSc Data Science",
        "level": "master",
        "field": "Data science",
        "language": "English",
        "format": "on_campus",
        "official_url": "https://example.edu/msc-ds",
    }
    return dict(body, **changes)


def make_programme(client, admin, university_id, **changes):
    return make(client, admin, "/admin/programmes", programme_body(university_id, **changes))


def requirement_body(source_id, **changes):
    body = {
        "source_id": source_id,
        "kind": "gpa_min",
        "label": "Minimum GPA",
        "operator": "gte",
        "value": 3.0,
        "pathway": "Standard entry",
    }
    return dict(body, **changes)


def make_requirement(client, admin, programme_id, source_id, **changes):
    return make(
        client,
        admin,
        "/admin/programmes/%d/requirements" % programme_id,
        requirement_body(source_id, **changes),
    )


def deadline_body(source_id, **changes):
    body = {
        "source_id": source_id,
        "kind": "application",
        "label": "Application deadline",
        "operator": "lte",
        "due_date": "2027-01-15",
        "pathway": "Standard entry",
    }
    return dict(body, **changes)


def make_deadline(client, admin, programme_id, source_id, **changes):
    return make(
        client,
        admin,
        "/admin/programmes/%d/deadlines" % programme_id,
        deadline_body(source_id, **changes),
    )


@pytest.fixture
def base(client, admin):
    """A university, a programme and a Tier 1 source, all entered through the API."""
    university = make_university(client, admin)
    return {
        "university": university["id"],
        "programme": make_programme(client, admin, university["id"])["id"],
        "source": make_source(client, admin)["id"],
    }


def verify(client, conn, admin, requirement, source, **body):
    """Archive a snapshot (no API for that yet) and verify the requirement through the API."""
    add_snapshot(conn, source)
    response = client.patch(
        "/admin/requirements/%d/status" % requirement,
        json=dict(body, status="verified"),
        headers=admin,
    )
    assert response.status_code == 200, response.text


def log(conn, requirement):
    return conn.execute(
        "SELECT admin_id, from_status, to_status, note FROM verification_log "
        "WHERE requirement_id = %s ORDER BY id",
        (requirement,),
    ).fetchall()


# --- a complete programme through the API ---------------------------------------------------------


def test_a_complete_programme_can_be_entered_with_the_api_alone(client, conn, admin, admin_id):
    university = make_university(client, admin)
    official = make_source(client, admin)
    ranking = make_source(client, admin, url="https://ranking.example/ds", title="Ranking", tier=3)
    programme = make_programme(client, admin, university["id"])
    pid = programme["id"]

    gpa = make_requirement(client, admin, pid, official["id"])
    language = make_requirement(
        client, admin, pid, official["id"],
        kind="language_min", label="IELTS overall", value=6.5, test="ielts", section_min=6.0,
        unit="band",
    )  # fmt: skip
    degree = make_requirement(
        client, admin, pid, official["id"],
        kind="degree_required", label="Bachelor's degree", operator="in", value=["bachelor"],
    )  # fmt: skip
    exam = make_requirement(
        client, admin, pid, ranking["id"], kind="exam_required", label="GRE", operator="eq",
        value="GRE", pathway="Standard entry",
    )  # fmt: skip
    work = make_requirement(
        client, admin, pid, official["id"],
        kind="work_experience_min", label="Years of work", value=2, unit="years",
    )  # fmt: skip
    unknown = make_requirement(client, admin, pid, official["id"], label="Portfolio", value=None,
                               kind="documents_ready")  # fmt: skip
    application = make_deadline(client, admin, pid, official["id"])
    scholarship = make_deadline(
        client, admin, pid, official["id"], kind="scholarship", label="Scholarship", due_date=None
    )

    detail = client.get("/admin/programmes/%d" % pid, headers=admin).json()
    assert detail["slug"] == "example-msc-data-science"
    statuses = {r["label"]: r["status"] for r in detail["requirements"]}
    assert statuses == {
        "Minimum GPA": "unverified",
        "IELTS overall": "unverified",
        "Bachelor's degree": "unverified",
        "GRE": "unverified",
        "Years of work": "unverified",
        "Portfolio": "missing",
    }
    assert {d["label"]: d["status"] for d in detail["deadlines"]} == {
        "Application deadline": "unverified",
        "Scholarship": "missing",
    }
    stored_language = next(r for r in detail["requirements"] if r["id"] == language["id"])
    assert (stored_language["test"], stored_language["section_min"], stored_language["unit"]) == (
        "ielts", 6.0, "band",
    )  # fmt: skip
    assert next(r for r in detail["requirements"] if r["id"] == degree["id"])["value"] == [
        "bachelor"
    ]

    # The records wait in the verification queue, and the Tier 1 ones can be verified.
    queue = client.get("/admin/queue", headers=admin).json()
    assert queue["counts"] == {"conflict": 0, "stale": 0, "missing": 1, "unverified": 5}
    verify(client, conn, admin, gpa["id"], official["id"])
    verify(client, conn, admin, language["id"], official["id"])
    assert (
        client.get("/admin/requirements/%d" % gpa["id"], headers=admin).json()["status"]
        == "verified"
    )
    assert [e["to_status"] for e in log(conn, gpa["id"])] == ["verified"]
    # A Tier 3 source cannot make the GRE requirement Verified.
    add_snapshot(conn, ranking["id"])
    refused = client.patch(
        "/admin/requirements/%d/status" % exam["id"], json={"status": "verified"}, headers=admin
    )
    assert refused.status_code == 409
    assert (work["status"], unknown["status"], application["status"]) == (
        "unverified", "missing", "unverified",
    )  # fmt: skip
    assert scholarship["due_date"] is None


def test_lists_and_gets_return_what_was_entered(client, admin, base):
    other = make_university(client, admin, name="Northfield Institute", country="United States")
    make_programme(client, admin, other["id"], slug="northfield-bsc", name="BSc", level="bachelor")
    assert [u["name"] for u in client.get("/admin/universities", headers=admin).json()] == [
        "Example University",
        "Northfield Institute",
    ]
    assert (
        client.get("/admin/universities/%d" % base["university"], headers=admin).json()["id"]
        == base["university"]
    )
    assert [p["slug"] for p in client.get("/admin/programmes", headers=admin).json()] == [
        "northfield-bsc",
        "example-msc-data-science",
    ]
    only = client.get("/admin/programmes?university_id=%d" % other["id"], headers=admin).json()
    assert [p["slug"] for p in only] == ["northfield-bsc"]
    assert client.get("/admin/sources/%d" % base["source"], headers=admin).json()["tier"] == 1
    assert [s["title"] for s in client.get("/admin/sources?limit=1", headers=admin).json()] == [
        "Admissions page"
    ]
    for path in ("universities", "sources", "programmes", "requirements", "deadlines"):
        assert client.get("/admin/%s/999999" % path, headers=admin).status_code == 404


# --- validation -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "path, body",
    [
        ("universities", {"name": " ", "country": "Kazakhstan"}),
        ("universities", {"name": "X", "country": "Y", "website_url": "ftp://example.edu"}),
        ("universities", {"name": "X"}),
        ("universities", {"name": "X", "country": "Y", "id": 7}),  # unknown field
        ("sources", dict(SOURCE, url="example.edu")),
        ("sources", dict(SOURCE, url="https://exa mple.edu")),
        ("sources", dict(SOURCE, tier=0)),
        ("sources", dict(SOURCE, tier=4)),
        ("sources", dict(SOURCE, title="")),
    ],
)
def test_invalid_university_or_source_is_422_and_nothing_is_created(
    client, conn, admin, path, body
):
    response = client.post("/admin/" + path, json=body, headers=admin)
    assert response.status_code == 422
    assert count(conn, path) == 0


@pytest.mark.parametrize(
    "changes",
    [
        {"slug": "Not A Slug"},
        {"slug": "double--dash"},
        {"slug": ""},
        {"level": "diploma"},
        {"format": "remote"},
        {"name": " "},
        {"official_url": "mailto:a@example.edu"},
        {"university_id": 0},
        {"status": "verified"},
    ],
)
def test_invalid_programme_is_422(client, conn, admin, base, changes):
    response = client.post(
        "/admin/programmes",
        json=dict(programme_body(base["university"], slug="other"), **changes),
        headers=admin,
    )
    assert response.status_code == 422
    assert count(conn, "programmes") == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"kind": "visa"},
        {"operator": "ne"},
        {"label": ""},
        {"pathway": " "},
        {"value": "3.0"},  # gte needs a number
        {"value": True},
        {"value": -1},
        {"value": 4.5},  # a GPA threshold is 0 to 4
        {"operator": "in", "value": 3},
        {"operator": "in", "value": []},
        {"operator": "eq", "value": [1]},
        {"kind": "language_min", "value": 6.5},  # names no test
        {"test": "gre"},
        {"test": "toefl", "section_min": 6.0},  # section minimum is IELTS only
        {"kind": "language_min", "test": "ielts", "section_min": 9.5},
        {"kind": "language_min", "test": "ielts", "section_min": 6.25},
        {"status": "verified"},  # a record is never created Verified
        {"snapshot_id": 1},
    ],
)
def test_invalid_requirement_is_422(client, conn, admin, base, changes):
    response = client.post(
        "/admin/programmes/%d/requirements" % base["programme"],
        json=requirement_body(base["source"], **changes),
        headers=admin,
    )
    assert response.status_code == 422, response.text
    assert count(conn, "requirements") == 0


@pytest.mark.parametrize(
    "changes", [{"kind": "visa"}, {"operator": "in"}, {"due_date": "tomorrow"}, {"label": " "}]
)
def test_invalid_deadline_is_422(client, conn, admin, base, changes):
    response = client.post(
        "/admin/programmes/%d/deadlines" % base["programme"],
        json=deadline_body(base["source"], **changes),
        headers=admin,
    )
    assert response.status_code == 422
    assert count(conn, "deadlines") == 0


def test_a_validation_error_does_not_echo_the_submitted_values(client, admin):
    response = client.post(
        "/admin/sources", json=dict(SOURCE, url="secret-looking value"), headers=admin
    )
    assert response.status_code == 422
    assert "secret-looking" not in response.text


def test_references_to_records_that_do_not_exist(client, conn, admin, base):
    programme = client.post(
        "/admin/programmes", json=programme_body(999999, slug="orphan"), headers=admin
    )
    requirement = client.post(
        "/admin/programmes/%d/requirements" % base["programme"],
        json=requirement_body(999999),
        headers=admin,
    )
    assert (programme.status_code, requirement.status_code) == (422, 422)
    missing_programme = client.post(
        "/admin/programmes/999999/requirements",
        json=requirement_body(base["source"]),
        headers=admin,
    )
    assert missing_programme.status_code == 404
    assert (
        client.post(
            "/admin/programmes/999999/deadlines", json=deadline_body(base["source"]), headers=admin
        ).status_code
        == 404
    )
    assert (count(conn, "programmes"), count(conn, "requirements")) == (1, 0)


def test_duplicates_are_409(client, admin, base):
    assert client.post("/admin/universities", json=UNIVERSITY, headers=admin).status_code == 409
    assert client.post("/admin/sources", json=SOURCE, headers=admin).status_code == 409
    same_slug = programme_body(base["university"], name="Other name")
    assert client.post("/admin/programmes", json=same_slug, headers=admin).status_code == 409
    same_programme = programme_body(base["university"], slug="another-slug")
    assert client.post("/admin/programmes", json=same_programme, headers=admin).status_code == 409
    # The connection is still usable after each refusal.
    assert make_programme(client, admin, base["university"], slug="ok", name="Other", level="phd")


# --- update ---------------------------------------------------------------------------------------


def test_university_update_is_partial_and_null_clears_the_website(client, admin, base):
    url = "/admin/universities/%d" % base["university"]
    changed = client.patch(url, json={"country": "Kazakhstan (Astana)"}, headers=admin).json()
    assert changed["country"] == "Kazakhstan (Astana)" and changed["name"] == "Example University"
    assert changed["website_url"] == "https://example.edu"
    assert (
        client.patch(url, json={"website_url": None}, headers=admin).json()["website_url"] is None
    )
    assert client.patch(url, json={"name": None}, headers=admin).status_code == 422  # not nullable
    assert client.patch(url, json={}, headers=admin).status_code == 422  # nothing to change
    assert client.patch(url, json={"name": " "}, headers=admin).status_code == 422
    assert (
        client.patch("/admin/universities/999999", json={"name": "X"}, headers=admin).status_code
        == 404
    )


def test_programme_update_moves_it_and_keeps_the_rules(client, admin, base):
    second = make_university(client, admin, name="Northfield Institute", country="United States")
    url = "/admin/programmes/%d" % base["programme"]
    moved = client.patch(
        url, json={"university_id": second["id"], "format": "hybrid"}, headers=admin
    )
    assert (moved.json()["university_id"], moved.json()["format"]) == (second["id"], "hybrid")
    other = make_programme(client, admin, second["id"], slug="other", name="Other")
    assert client.patch(url, json={"slug": other["slug"]}, headers=admin).status_code == 409
    assert client.patch(url, json={"slug": "Bad Slug"}, headers=admin).status_code == 422
    assert client.patch(url, json={"university_id": 999999}, headers=admin).status_code == 422


def test_a_source_title_can_always_change_but_url_and_tier_only_while_unused(client, conn, admin):
    source = make_source(client, admin)
    url = "/admin/sources/%d" % source["id"]
    assert (
        client.patch(
            url, json={"tier": 2, "url": "https://example.edu/new"}, headers=admin
        ).status_code
        == 200
    )

    university = make_university(client, admin)
    programme = make_programme(client, admin, university["id"])
    make_requirement(client, admin, programme["id"], source["id"])
    assert client.patch(url, json={"title": "Renamed"}, headers=admin).json()["title"] == "Renamed"
    for body in ({"tier": 1}, {"url": "https://example.edu/other"}):
        response = client.patch(url, json=body, headers=admin)
        assert response.status_code == 409
    assert (
        client.patch(url, json={"tier": 2}, headers=admin).status_code == 200
    )  # same value: no change
    assert client.patch(url, json={"url": "bad"}, headers=admin).status_code == 422
    assert client.get(url, headers=admin).json()["tier"] == 2


def test_requirement_label_change_keeps_the_verification(client, conn, admin, base):
    requirement = make_requirement(client, admin, base["programme"], base["source"])["id"]
    verify(client, conn, admin, requirement, base["source"])
    url = "/admin/requirements/%d" % requirement
    response = client.patch(
        url, json={"label": "Minimum GPA (4.0 scale)", "unit": "points"}, headers=admin
    )
    assert response.status_code == 200
    assert (response.json()["status"], response.json()["label"]) == (
        "verified",
        "Minimum GPA (4.0 scale)",
    )
    # Writing the same value again (3 and 3.0 are one number) is not an edit either.
    assert client.patch(url, json={"value": 3}, headers=admin).json()["status"] == "verified"
    assert [e["to_status"] for e in log(conn, requirement)] == ["verified"]


@pytest.mark.parametrize(
    "body",
    [{"value": 3.5}, {"operator": "lte"}, {"source_id": "second"}, {"kind": "work_experience_min"}],
)
def test_editing_what_a_verified_requirement_says_takes_the_verification_away(
    client, conn, admin, admin_id, base, body
):
    requirement = make_requirement(client, admin, base["programme"], base["source"])["id"]
    verify(client, conn, admin, requirement, base["source"])
    if body.get("source_id") == "second":
        body = {"source_id": make_source(client, admin, url="https://example.edu/other")["id"]}
    response = client.patch("/admin/requirements/%d" % requirement, json=body, headers=admin)
    assert response.status_code == 200, response.text
    row = response.json()
    assert (row["status"], row["verified_at"], row["valid_until"]) == ("unverified", None, None)
    stored = conn.execute(
        "SELECT snapshot_id, source_changed_at FROM requirements WHERE id = %s", (requirement,)
    ).fetchone()
    assert (stored["snapshot_id"], stored["source_changed_at"]) == (None, None)
    entries = log(conn, requirement)
    assert [(e["from_status"], e["to_status"]) for e in entries] == [
        ("unverified", "verified"),
        ("verified", "unverified"),
    ]
    assert entries[1]["admin_id"] == admin_id
    assert list(body)[0] in entries[1]["note"]


def test_removing_the_value_of_a_verified_requirement_is_refused(client, conn, admin, base):
    requirement = make_requirement(client, admin, base["programme"], base["source"])["id"]
    verify(client, conn, admin, requirement, base["source"])
    response = client.patch(
        "/admin/requirements/%d" % requirement, json={"value": None}, headers=admin
    )
    assert response.status_code == 409
    assert "status" in response.json()["detail"]
    row = client.get("/admin/requirements/%d" % requirement, headers=admin).json()
    assert (row["status"], row["value"]) == ("verified", 3.0)
    assert len(log(conn, requirement)) == 1


def test_value_removed_and_added_moves_between_unverified_and_missing_with_a_log(
    client, conn, admin, base
):
    requirement = make_requirement(client, admin, base["programme"], base["source"])["id"]
    url = "/admin/requirements/%d" % requirement
    assert client.patch(url, json={"value": None}, headers=admin).json()["status"] == "missing"
    assert client.patch(url, json={"value": 3.2}, headers=admin).json()["status"] == "unverified"
    assert [(e["from_status"], e["to_status"]) for e in log(conn, requirement)] == [
        ("unverified", "missing"),
        ("missing", "unverified"),
    ]
    # Editing an Unverified record changes no status, so nothing is logged.
    assert client.patch(url, json={"value": 3.3}, headers=admin).json()["value"] == 3.3
    assert len(log(conn, requirement)) == 2


@pytest.mark.parametrize("stored_status", ["stale", "conflict"])
def test_editing_a_stale_or_conflicting_requirement_makes_it_unverified(
    client, conn, admin, base, stored_status
):
    requirement = make_requirement(client, admin, base["programme"], base["source"])["id"]
    verify(client, conn, admin, requirement, base["source"])
    body = {"status": stored_status}
    if stored_status == "conflict":
        body["note"] = NOTE
    status_url = "/admin/requirements/%d/status" % requirement
    assert client.patch(status_url, json=body, headers=admin).status_code == 200
    row = client.patch(
        "/admin/requirements/%d" % requirement, json={"value": 3.8}, headers=admin
    ).json()
    assert (row["status"], row["conflict_note"]) == ("unverified", None)
    assert log(conn, requirement)[-1]["from_status"] == stored_status


def test_a_requirement_is_validated_as_a_whole_when_updated(client, admin, base):
    requirement = make_requirement(client, admin, base["programme"], base["source"])["id"]
    url = "/admin/requirements/%d" % requirement
    for body in (
        {"operator": "in"},  # the stored value 3.0 is not a list
        {"kind": "language_min"},  # names no test
        {"value": 4.5},
        {"section_min": 6.0},  # no IELTS test
        {"kind": "visa"},
        {"source_id": 999999},
        {"label": None},
        {},
    ):
        assert client.patch(url, json=body, headers=admin).status_code in (422,), body
    ok = client.patch(url, json={"operator": "in", "value": ["a"]}, headers=admin)
    assert ok.status_code == 200 and ok.json()["value"] == ["a"]
    assert (
        client.patch("/admin/requirements/999999", json={"label": "x"}, headers=admin).status_code
        == 404
    )


def test_deadline_update_follows_the_same_status_rules(client, conn, admin, base):
    deadline = make_deadline(client, admin, base["programme"], base["source"])["id"]
    url = "/admin/deadlines/%d" % deadline
    assert (
        client.patch(url, json={"label": "Final deadline"}, headers=admin).json()["status"]
        == "unverified"
    )
    assert client.patch(url, json={"due_date": None}, headers=admin).json()["status"] == "missing"
    assert (
        client.patch(url, json={"due_date": "2027-02-01"}, headers=admin).json()["status"]
        == "unverified"
    )
    assert client.patch(url, json={"due_date": "soon"}, headers=admin).status_code == 422
    assert client.patch(url, json={"operator": "ne"}, headers=admin).status_code == 422
    assert client.patch(url, json={"label": None}, headers=admin).status_code == 422
    assert (
        client.patch("/admin/deadlines/999999", json={"label": "x"}, headers=admin).status_code
        == 404
    )

    # Verified deadlines come from the database (there is no verification API for them yet).
    conn.execute(
        "UPDATE deadlines SET status = 'verified', verified_at = %s, valid_until = %s "
        "WHERE id = %s",
        (TODAY, TODAY + timedelta(days=90), deadline),
    )
    assert (
        client.patch(url, json={"label": "Renamed"}, headers=admin).json()["status"] == "verified"
    )
    assert client.patch(url, json={"due_date": None}, headers=admin).status_code == 409
    moved = client.patch(url, json={"due_date": "2027-03-01"}, headers=admin).json()
    assert (moved["status"], moved["verified_at"], moved["valid_until"]) == (
        "unverified",
        None,
        None,
    )


# --- delete ---------------------------------------------------------------------------------------


def test_delete_removes_records_nobody_depends_on(client, conn, admin):
    university = make_university(client, admin)
    source = make_source(client, admin)
    assert (
        client.delete("/admin/universities/%d" % university["id"], headers=admin).status_code == 204
    )
    assert client.delete("/admin/sources/%d" % source["id"], headers=admin).status_code == 204
    assert (count(conn, "universities"), count(conn, "sources")) == (0, 0)
    assert (
        client.delete("/admin/universities/%d" % university["id"], headers=admin).status_code == 404
    )
    assert client.delete("/admin/sources/%d" % source["id"], headers=admin).status_code == 404


def test_a_university_with_programmes_and_a_source_in_use_cannot_be_deleted(
    client, conn, admin, base
):
    make_requirement(client, admin, base["programme"], base["source"])
    assert (
        client.delete("/admin/universities/%d" % base["university"], headers=admin).status_code
        == 409
    )
    assert client.delete("/admin/sources/%d" % base["source"], headers=admin).status_code == 409
    assert (count(conn, "universities"), count(conn, "sources")) == (1, 1)
    # The same after the savepoint: the connection still works.
    assert client.get("/admin/universities", headers=admin).status_code == 200


def test_deleting_a_programme_deletes_its_requirements_and_deadlines(client, conn, admin, base):
    make_requirement(client, admin, base["programme"], base["source"])
    make_deadline(client, admin, base["programme"], base["source"])
    assert (
        client.delete("/admin/programmes/%d" % base["programme"], headers=admin).status_code == 204
    )
    assert (count(conn, "requirements"), count(conn, "deadlines")) == (0, 0)
    # With the programme gone, the university and the source can be deleted too.
    assert (
        client.delete("/admin/universities/%d" % base["university"], headers=admin).status_code
        == 204
    )
    assert client.delete("/admin/sources/%d" % base["source"], headers=admin).status_code == 204


def test_a_programme_with_applications_or_verification_history_cannot_be_deleted(
    client, conn, admin, base
):
    url = "/admin/programmes/%d" % base["programme"]
    requirement = make_requirement(client, admin, base["programme"], base["source"])["id"]
    verify(client, conn, admin, requirement, base["source"])  # writes a log row
    assert client.delete(url, headers=admin).status_code == 409
    assert client.delete("/admin/requirements/%d" % requirement, headers=admin).status_code == 409
    assert count(conn, "requirements") == 1

    other = make_programme(client, admin, base["university"], slug="other", name="Other")
    student = _user(conn, "student@example.com", "applicant")
    conn.execute(
        "INSERT INTO applications (user_id, programme_id) VALUES (%s, %s)", (student, other["id"])
    )
    assert client.delete("/admin/programmes/%d" % other["id"], headers=admin).status_code == 409


def test_a_requirement_and_a_deadline_without_history_can_be_deleted(client, conn, admin, base):
    requirement = make_requirement(client, admin, base["programme"], base["source"])["id"]
    deadline = make_deadline(client, admin, base["programme"], base["source"])["id"]
    assert client.delete("/admin/requirements/%d" % requirement, headers=admin).status_code == 204
    assert client.delete("/admin/deadlines/%d" % deadline, headers=admin).status_code == 204
    assert client.delete("/admin/requirements/%d" % requirement, headers=admin).status_code == 404
    assert client.delete("/admin/deadlines/%d" % deadline, headers=admin).status_code == 404
    assert (count(conn, "requirements"), count(conn, "deadlines")) == (0, 0)


# --- who may call it ------------------------------------------------------------------------------


def test_an_applicant_cannot_write_anything(client, conn, admin, base, applicant):
    requirement = make_requirement(client, admin, base["programme"], base["source"])["id"]
    before = {t: count(conn, t) for t in ("universities", "sources", "programmes", "requirements")}
    calls = [
        ("post", "/admin/universities", UNIVERSITY),
        ("patch", "/admin/universities/%d" % base["university"], {"name": "Hacked"}),
        ("delete", "/admin/universities/%d" % base["university"], None),
        ("post", "/admin/sources", dict(SOURCE, url="https://other.example")),
        ("patch", "/admin/programmes/%d" % base["programme"], {"name": "Hacked"}),
        ("delete", "/admin/programmes/%d" % base["programme"], None),
        ("patch", "/admin/requirements/%d" % requirement, {"value": 1}),
        ("delete", "/admin/requirements/%d" % requirement, None),
        ("get", "/admin/programmes/%d" % base["programme"], None),
    ]
    for method, path, body in calls:
        kwargs = {"json": body} if body is not None else {}
        assert getattr(client, method)(path, headers=applicant, **kwargs).status_code == 403, path
        assert getattr(client, method)(path, **kwargs).status_code == 401, path
    assert {t: count(conn, t) for t in before} == before
    assert client.get("/admin/requirements/%d" % requirement, headers=admin).json()["value"] == 3.0
