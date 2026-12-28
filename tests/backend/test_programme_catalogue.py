"""Programme catalogue API: filters, one programme in full, the OpenAPI contract (DIP-35)."""

from datetime import date, timedelta

import jsonschema
import pytest
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

from app.db import get_conn
from app.dependencies import get_today
from app.main import app
from helpers import add_snapshot

TODAY = date(2026, 12, 10)


def _one(conn, query, params=()):
    return conn.execute(query, params).fetchone()


@pytest.fixture
def client(conn):
    conn.execute("SELECT 1")
    app.dependency_overrides[get_conn] = lambda: conn
    app.dependency_overrides[get_today] = lambda: TODAY
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


# A small pilot-style dataset: three universities in three countries, programmes at all three
# levels in three fields. The slug tells which is which.
UNIVERSITIES = [
    ("Example University", "Kazakhstan"),
    ("Northfield Institute", "United States"),
    ("Westbridge University", "United Kingdom"),
]
PROGRAMMES = [
    # slug, university, name, level, field
    ("ex-bsc-cs", 0, "BSc Computer Science", "bachelor", "Computer science"),
    ("ex-msc-ds", 0, "MSc Data Science", "master", "Data science"),
    ("ex-phd-cs", 0, "PhD Computer Science", "phd", "Computer science"),
    ("nf-bsc-econ", 1, "BSc Economics", "bachelor", "Economics"),
    ("nf-msc-ds", 1, "MSc Data Science", "master", "Data science"),
    ("wb-msc-cs", 2, "MSc Computer Science", "master", "Computer science"),
    ("wb-phd-econ", 2, "PhD Economics", "phd", "Economics"),
]


@pytest.fixture
def data(conn):
    universities = [
        _one(
            conn,
            "INSERT INTO universities (name, country, website_url) VALUES (%s, %s, %s) "
            "RETURNING id",
            (name, country, "https://%s.example.edu" % name.split()[0].lower()),
        )["id"]
        for name, country in UNIVERSITIES
    ]
    programmes = {}
    for slug, uni, name, level, field in PROGRAMMES:
        programmes[slug] = _one(
            conn,
            "INSERT INTO programmes (university_id, slug, name, level, field, language, format, "
            "official_url) VALUES (%s, %s, %s, %s, %s, 'English', 'on_campus', %s) RETURNING id",
            (universities[uni], slug, name, level, field, "https://example.edu/" + slug),
        )["id"]
    tier1 = _one(
        conn,
        "INSERT INTO sources (url, title, tier) VALUES "
        "('https://example.edu/admissions', 'Admissions page', 1) RETURNING id",
    )["id"]
    tier2 = _one(
        conn,
        "INSERT INTO sources (url, title, tier) VALUES "
        "('https://news.example/post', 'News article', 2) RETURNING id",
    )["id"]
    add_snapshot(conn, tier1)
    add_snapshot(conn, tier2)
    return {"programmes": programmes, "tier1": tier1, "tier2": tier2}


def add_requirement(conn, data, slug, label, status, source="tier1", value=3.0, **changes):
    """One requirement row; a Verified one points to its source's snapshot."""
    row = {
        "kind": "gpa_min",
        "operator": "gte",
        "verified_at": TODAY - timedelta(days=30) if status in ("verified", "stale") else None,
        "valid_until": TODAY + timedelta(days=60) if status in ("verified", "stale") else None,
        "conflict_note": "Two pages disagree" if status == "conflict" else None,
    }
    row.update(changes)
    return _one(
        conn,
        "INSERT INTO requirements (programme_id, source_id, kind, label, operator, value, "
        "pathway, status, verified_at, valid_until, conflict_note, snapshot_id) "
        "VALUES (%s, %s, %s, %s, %s, %s, 'Standard entry', %s, %s, %s, %s, "
        "CASE WHEN %s THEN (SELECT max(id) FROM source_snapshots WHERE source_id = %s) END) "
        "RETURNING id",
        (
            data["programmes"][slug],
            data[source],
            row["kind"],
            label,
            row["operator"],
            None if status == "missing" else Jsonb(value),
            status,
            row["verified_at"],
            row["valid_until"],
            row["conflict_note"],
            status in ("verified", "stale"),
            data[source],
        ),
    )["id"]


def slugs(response):
    assert response.status_code == 200, response.text
    return [item["slug"] for item in response.json()["items"]]


ALL = [p[0] for p in PROGRAMMES]  # Example, then Northfield, then Westbridge; by name inside


# --- GET /programs: filters -----------------------------------------------------------------------


def test_without_filters_every_programme_is_listed_by_university_and_name(client, data):
    response = client.get("/programs")
    assert slugs(response) == [
        "ex-bsc-cs",
        "ex-msc-ds",
        "ex-phd-cs",
        "nf-bsc-econ",
        "nf-msc-ds",
        "wb-msc-cs",
        "wb-phd-econ",
    ]
    assert response.json()["total"] == 7
    first = response.json()["items"][0]
    assert first["university"] == {
        "id": first["university"]["id"],
        "name": "Example University",
        "country": "Kazakhstan",
        "website_url": "https://example.example.edu",
    }


@pytest.mark.parametrize(
    "level, expected",
    [
        ("bachelor", ["ex-bsc-cs", "nf-bsc-econ"]),
        ("master", ["ex-msc-ds", "nf-msc-ds", "wb-msc-cs"]),
        ("phd", ["ex-phd-cs", "wb-phd-econ"]),
    ],
)
def test_filter_by_degree_level(client, data, level, expected):
    response = client.get("/programs", params={"level": level})
    assert slugs(response) == expected
    assert response.json()["total"] == len(expected)


def test_several_levels_are_alternatives(client, data):
    response = client.get("/programs", params={"level": ["bachelor", "phd"]})
    assert slugs(response) == ["ex-bsc-cs", "ex-phd-cs", "nf-bsc-econ", "wb-phd-econ"]


@pytest.mark.parametrize(
    "country, expected",
    [
        ("Kazakhstan", ["ex-bsc-cs", "ex-msc-ds", "ex-phd-cs"]),
        ("kazakhstan", ["ex-bsc-cs", "ex-msc-ds", "ex-phd-cs"]),  # case does not matter
        ("  United States ", ["nf-bsc-econ", "nf-msc-ds"]),
        ("United Kingdom", ["wb-msc-cs", "wb-phd-econ"]),
        ("France", []),
    ],
)
def test_filter_by_country(client, data, country, expected):
    response = client.get("/programs", params={"country": country})
    assert slugs(response) == expected
    assert response.json()["total"] == len(expected)


def test_several_countries_are_alternatives(client, data):
    response = client.get("/programs", params={"country": ["Kazakhstan", "United Kingdom"]})
    assert slugs(response) == ["ex-bsc-cs", "ex-msc-ds", "ex-phd-cs", "wb-msc-cs", "wb-phd-econ"]


@pytest.mark.parametrize(
    "field, expected",
    [
        ("Computer science", ["ex-bsc-cs", "ex-phd-cs", "wb-msc-cs"]),
        ("data science", ["ex-msc-ds", "nf-msc-ds"]),
        ("Economics", ["nf-bsc-econ", "wb-phd-econ"]),
        ("Physics", []),
    ],
)
def test_filter_by_field(client, data, field, expected):
    assert slugs(client.get("/programs", params={"field": field})) == expected


@pytest.mark.parametrize(
    "params, expected",
    [
        ({"level": "master", "country": "Kazakhstan"}, ["ex-msc-ds"]),
        ({"level": "master", "field": "Data science"}, ["ex-msc-ds", "nf-msc-ds"]),
        (
            {"level": "master", "field": "Data science", "country": "United States"},
            ["nf-msc-ds"],
        ),
        ({"country": ["Kazakhstan", "United States"], "field": "Economics"}, ["nf-bsc-econ"]),
        ({"level": "phd", "country": "United States"}, []),  # nothing matches both
        (
            {"level": ["bachelor", "master"], "field": "Computer science"},
            ["ex-bsc-cs", "wb-msc-cs"],
        ),
    ],
)
def test_filters_combine_with_and(client, data, params, expected):
    assert slugs(client.get("/programs", params=params)) == expected


def test_an_empty_filter_value_is_ignored(client, data):
    assert slugs(client.get("/programs", params={"country": " ", "field": ""})) == ALL


@pytest.mark.parametrize(
    "params",
    [{"level": "diploma"}, {"level": "Master"}, {"limit": 0}, {"limit": 201}, {"offset": -1}],
)
def test_invalid_parameters_are_422(client, data, params):
    assert client.get("/programs", params=params).status_code == 422


def test_paging_keeps_the_total(client, data):
    first = client.get("/programs", params={"limit": 3}).json()
    second = client.get("/programs", params={"limit": 3, "offset": 3}).json()
    beyond = client.get("/programs", params={"limit": 3, "offset": 50}).json()
    assert first["total"] == second["total"] == beyond["total"] == 7
    assert [i["slug"] for i in first["items"] + second["items"]] == ALL[:6]
    assert (first["limit"], second["offset"], beyond["items"]) == (3, 3, [])
    filtered = client.get("/programs", params={"level": "master", "limit": 1, "offset": 1}).json()
    assert (filtered["total"], [i["slug"] for i in filtered["items"]]) == (3, ["nf-msc-ds"])


def test_the_list_needs_no_account(client, data):
    assert client.get("/programs").status_code == 200  # no Authorization header
    assert client.get("/programs/%d" % data["programmes"]["ex-msc-ds"]).status_code == 200


def test_the_list_counts_the_requirements_that_are_verified_today(client, conn, data):
    add_requirement(conn, data, "ex-msc-ds", "GPA", "verified")
    add_requirement(conn, data, "ex-msc-ds", "IELTS", "unverified")
    add_requirement(conn, data, "ex-msc-ds", "Degree", "missing")
    # Verified, but valid_until is the day before today: Stale, so not counted.
    add_requirement(
        conn, data, "ex-msc-ds", "GRE", "verified", valid_until=TODAY - timedelta(days=1)
    )
    # Verified on its last valid day: still counted.
    add_requirement(conn, data, "ex-msc-ds", "Work", "verified", valid_until=TODAY)
    items = {i["slug"]: i for i in client.get("/programs").json()["items"]}
    assert (
        items["ex-msc-ds"]["requirements_total"],
        items["ex-msc-ds"]["requirements_verified"],
    ) == (5, 2)
    assert (
        items["ex-bsc-cs"]["requirements_total"],
        items["ex-bsc-cs"]["requirements_verified"],
    ) == (0, 0)


# --- GET /programs/{id} ---------------------------------------------------------------------------


def test_a_programme_is_returned_with_requirements_status_source_and_verification_date(
    client, conn, data
):
    pid = data["programmes"]["ex-msc-ds"]
    verified = add_requirement(conn, data, "ex-msc-ds", "Minimum GPA", "verified")
    add_requirement(conn, data, "ex-msc-ds", "Degree", "missing")
    add_requirement(conn, data, "ex-msc-ds", "IELTS", "unverified", source="tier2", value=6.5)
    add_requirement(conn, data, "ex-msc-ds", "GRE", "conflict", value=310)
    add_requirement(conn, data, "ex-bsc-cs", "Other programme", "verified")  # not in this answer
    body = client.get("/programs/%d" % pid).json()

    assert (body["id"], body["slug"], body["level"], body["field"]) == (
        pid, "ex-msc-ds", "master", "Data science",
    )  # fmt: skip
    assert body["university"]["country"] == "Kazakhstan"
    assert (body["requirements_total"], body["requirements_verified"]) == (4, 1)
    by_label = {r["label"]: r for r in body["requirements"]}
    assert set(by_label) == {"Minimum GPA", "Degree", "IELTS", "GRE"}

    gpa = by_label["Minimum GPA"]
    assert gpa["id"] == verified and gpa["status"] == "verified" and gpa["value"] == 3.0
    assert gpa["source"] == {
        "url": "https://example.edu/admissions",
        "title": "Admissions page",
        "tier": 1,
    }
    assert gpa["verified_at"] == str(TODAY - timedelta(days=30))
    assert gpa["valid_until"] == str(TODAY + timedelta(days=60))
    assert (gpa["kind"], gpa["operator"], gpa["pathway"]) == ("gpa_min", "gte", "Standard entry")

    degree = by_label["Degree"]
    assert (degree["status"], degree["value"], degree["verified_at"]) == ("missing", None, None)
    assert by_label["IELTS"]["status"] == "unverified"
    assert by_label["IELTS"]["source"]["tier"] == 2
    assert by_label["GRE"]["status"] == "conflict"
    assert by_label["GRE"]["conflict_note"] == "Two pages disagree"


def test_the_status_is_the_one_that_holds_today(client, conn, data):
    pid = data["programmes"]["ex-msc-ds"]
    day_before = add_requirement(
        conn, data, "ex-msc-ds", "A", "verified", valid_until=TODAY - timedelta(days=1)
    )
    on_last_day = add_requirement(conn, data, "ex-msc-ds", "B", "verified", valid_until=TODAY)
    day_after = add_requirement(
        conn, data, "ex-msc-ds", "C", "verified", valid_until=TODAY + timedelta(days=1)
    )
    on_tier2 = add_requirement(conn, data, "ex-msc-ds", "D", "verified", source="tier2")
    shown = {r["id"]: r["status"] for r in client.get("/programs/%d" % pid).json()["requirements"]}
    assert shown == {
        day_before: "stale",
        on_last_day: "verified",
        day_after: "verified",
        on_tier2: "unverified",
    }


def test_deadlines_are_returned_with_status_source_and_date(client, conn, data):
    pid = data["programmes"]["ex-msc-ds"]
    conn.execute(
        "INSERT INTO deadlines (programme_id, source_id, kind, label, operator, due_date, "
        "pathway, status, verified_at, valid_until) VALUES "
        "(%s, %s, 'application', 'Application deadline', 'lte', '2027-01-15', 'Standard entry', "
        "'verified', %s, %s), "
        "(%s, %s, 'scholarship', 'Scholarship deadline', 'lte', NULL, 'Standard entry', "
        "'missing', NULL, NULL)",
        (pid, data["tier1"], TODAY - timedelta(days=10), TODAY + timedelta(days=100),
         pid, data["tier1"]),
    )  # fmt: skip
    deadlines = {d["label"]: d for d in client.get("/programs/%d" % pid).json()["deadlines"]}
    application = deadlines["Application deadline"]
    assert (application["due_date"], application["status"]) == ("2027-01-15", "verified")
    assert application["verified_at"] == str(TODAY - timedelta(days=10))
    assert application["source"]["url"] == "https://example.edu/admissions"
    assert (
        deadlines["Scholarship deadline"]["due_date"],
        deadlines["Scholarship deadline"]["status"],
    ) == (None, "missing")


def test_the_list_carries_the_application_deadline_with_its_status_today(client, conn, data):
    pid = data["programmes"]["ex-msc-ds"]
    conn.execute(
        "INSERT INTO deadlines (programme_id, source_id, kind, label, operator, due_date, "
        "pathway, status, verified_at, valid_until) VALUES "
        "(%s, %s, 'scholarship', 'Scholarship deadline', 'lte', '2027-02-01', 'Standard entry', "
        "'unverified', NULL, NULL), "
        "(%s, %s, 'application', 'Application deadline', 'lte', '2027-01-15', 'Standard entry', "
        "'verified', %s, %s)",
        (pid, data["tier1"], pid, data["tier1"], TODAY - timedelta(days=10),
         TODAY - timedelta(days=1)),
    )  # fmt: skip
    items = {i["slug"]: i for i in client.get("/programs").json()["items"]}
    deadline = items["ex-msc-ds"]["application_deadline"]
    # only the application deadline, and its status is the one that holds today (expired = stale)
    assert (deadline["label"], deadline["due_date"], deadline["status"]) == (
        "Application deadline",
        "2027-01-15",
        "stale",
    )
    assert deadline["source"]["tier"] == 1
    assert items["ex-bsc-cs"]["application_deadline"] is None
    detail = client.get("/programs/%d" % pid).json()
    assert detail["application_deadline"]["due_date"] == "2027-01-15"


def test_a_programme_without_records_has_empty_lists(client, data):
    body = client.get("/programs/%d" % data["programmes"]["ex-bsc-cs"]).json()
    assert (body["requirements"], body["deadlines"], body["requirements_total"]) == ([], [], 0)


def test_an_unknown_programme_is_404_and_a_bad_id_is_422(client, data):
    assert client.get("/programs/999999").status_code == 404
    assert client.get("/programs/ex-msc-ds").status_code == 422  # the id is a number


# --- the OpenAPI contract -------------------------------------------------------------------------


def _validate(instance, schema, spec):
    jsonschema.validate(instance, dict(schema, components=spec["components"]))


def test_the_routes_and_parameters_are_in_the_openapi_schema(client):
    spec = client.get("/openapi.json").json()
    listing = spec["paths"]["/programs"]["get"]
    assert {p["name"] for p in listing["parameters"]} == {
        "level", "country", "field", "limit", "offset",
    }  # fmt: skip
    level = next(p for p in listing["parameters"] if p["name"] == "level")
    array = next(s for s in level["schema"]["anyOf"] if s["type"] == "array")
    assert array["items"]["enum"] == ["bachelor", "master", "phd"]
    detail = spec["paths"]["/programs/{programme_id}"]["get"]
    assert {"200", "404", "422"} <= set(detail["responses"])
    assert "security" not in listing and "security" not in detail  # public


def test_responses_match_their_openapi_schemas(client, conn, data):
    add_requirement(conn, data, "ex-msc-ds", "GPA", "verified")
    add_requirement(conn, data, "ex-msc-ds", "Degree", "missing")
    add_requirement(conn, data, "ex-msc-ds", "IELTS", "unverified", source="tier2", value=6.5)
    conn.execute(
        "INSERT INTO deadlines (programme_id, source_id, kind, label, operator, due_date, "
        "pathway, status) VALUES (%s, %s, 'application', 'Deadline', 'lte', NULL, 'Standard "
        "entry', 'missing')",
        (data["programmes"]["ex-msc-ds"], data["tier1"]),
    )
    spec = client.get("/openapi.json").json()
    list_schema = spec["paths"]["/programs"]["get"]["responses"]["200"]["content"][
        "application/json"
    ]["schema"]
    detail_schema = spec["paths"]["/programs/{programme_id}"]["get"]["responses"]["200"]["content"][
        "application/json"
    ]["schema"]

    for params in ({}, {"level": "master"}, {"country": "France"}, {"limit": 2, "offset": 1}):
        _validate(client.get("/programs", params=params).json(), list_schema, spec)
    for pid in data["programmes"].values():
        _validate(client.get("/programs/%d" % pid).json(), detail_schema, spec)


def test_the_contract_check_rejects_a_wrong_response(client, data):
    spec = client.get("/openapi.json").json()
    schema = spec["paths"]["/programs"]["get"]["responses"]["200"]["content"]["application/json"][
        "schema"
    ]
    body = client.get("/programs").json()
    del body["items"][0]["university"]
    with pytest.raises(jsonschema.ValidationError):
        _validate(body, schema, spec)
    body = client.get("/programs").json()
    body["items"][0]["level"] = "diploma"
    with pytest.raises(jsonschema.ValidationError):
        _validate(body, schema, spec)
