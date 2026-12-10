"""GET /applications/{id}/eligibility: outcome, rule, applicant value, source and verification
date for every requirement, and the summary (DIP-39)."""

from datetime import date, timedelta

import jsonschema
import pytest
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

from app.config import get_settings
from app.db import get_conn
from app.dependencies import get_today
from app.main import app
from app.security import create_access_token
from helpers import add_snapshot
from test_auth import SECRET, make_settings

TODAY = date(2026, 12, 10)
PROFILE = {
    "current_degree": "bachelor",
    "gpa": {"value": 4.5, "scale": 5},
    "language_tests": [
        {
            "test": "ielts",
            "score": 6.0,
            "sections": {"listening": 6.0, "reading": 6.0, "writing": 6.0, "speaking": 6.0},
        }
    ],
    "exams": [{"name": "GRE", "state": "planned"}],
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


def user(conn, email, role="applicant"):
    user_id = _one(
        conn, "INSERT INTO users (email, role) VALUES (%s, %s) RETURNING id", (email, role)
    )["id"]
    token = create_access_token(user_id, role, SECRET, 30)
    return user_id, {"Authorization": "Bearer " + token}


@pytest.fixture
def me(conn):
    return user(conn, "applicant@example.com")


@pytest.fixture
def world(conn, me):
    """A programme, two sources and an application of the applicant to it."""
    university = _one(
        conn,
        "INSERT INTO universities (name, country) VALUES ('Example University', 'Kazakhstan') "
        "RETURNING id",
    )["id"]
    programme = _one(
        conn,
        "INSERT INTO programmes (university_id, slug, name, level, field, language, format, "
        "official_url) VALUES (%s, 'example-msc-data-science', 'MSc Data Science', 'master', "
        "'Data science', 'English', 'on_campus', 'https://example.edu/msc') RETURNING id",
        (university,),
    )["id"]
    tier1 = _one(
        conn,
        "INSERT INTO sources (url, title, tier) VALUES ('https://example.edu/admissions', "
        "'Admissions page', 1) RETURNING id",
    )["id"]
    tier2 = _one(
        conn,
        "INSERT INTO sources (url, title, tier) VALUES ('https://news.example/post', "
        "'News article', 2) RETURNING id",
    )["id"]
    add_snapshot(conn, tier1)
    application = _one(
        conn,
        "INSERT INTO applications (user_id, programme_id) VALUES (%s, %s) RETURNING id",
        (me[0], programme),
    )["id"]
    return {"programme": programme, "tier1": tier1, "tier2": tier2, "application": application}


def add_requirement(conn, world, label, kind, value, status="verified", source="tier1", **changes):
    row = {
        "operator": {"degree_required": "in", "exam_required": "eq", "documents_ready": "eq"}.get(
            kind, "gte"
        ),
        "test": None,
        "section_min": None,
        "pathway": "Standard entry",
        "verified_at": TODAY - timedelta(days=30) if status in ("verified", "stale") else None,
        "valid_until": TODAY + timedelta(days=60) if status in ("verified", "stale") else None,
        "conflict_note": "Two pages disagree" if status == "conflict" else None,
    }
    row.update(changes)
    return _one(
        conn,
        "INSERT INTO requirements (programme_id, source_id, kind, label, operator, value, test, "
        "section_min, pathway, status, verified_at, valid_until, conflict_note, snapshot_id) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, "
        "CASE WHEN %s THEN (SELECT max(id) FROM source_snapshots WHERE source_id = %s) END) "
        "RETURNING id",
        (
            world["programme"],
            world[source],
            kind,
            label,
            row["operator"],
            None if status == "missing" else Jsonb(value),
            row["test"],
            row["section_min"],
            row["pathway"],
            status,
            row["verified_at"],
            row["valid_until"],
            row["conflict_note"],
            status == "verified",
            world[source],
        ),
    )["id"]


@pytest.fixture
def requirements(conn, world):
    """Every status and kind: the dictionary gives each requirement's id by name."""
    ids = {}
    ids["gpa"] = add_requirement(conn, world, "Minimum GPA", "gpa_min", 3.5)
    ids["ielts"] = add_requirement(
        conn, world, "IELTS", "language_min", 6.5, test="ielts", section_min=6.0
    )
    ids["degree"] = add_requirement(conn, world, "Degree", "degree_required", ["bachelor"])
    ids["gre"] = add_requirement(conn, world, "GRE", "exam_required", "GRE")
    ids["work"] = add_requirement(conn, world, "Work experience", "work_experience_min", 2)
    ids["documents"] = add_requirement(conn, world, "Documents", "documents_ready", True)
    ids["unverified"] = add_requirement(
        conn, world, "Second GPA rule", "gpa_min", 3.0, status="unverified", source="tier2"
    )
    ids["stale"] = add_requirement(conn, world, "Stale rule", "gpa_min", 3.0, status="stale")
    ids["missing"] = add_requirement(conn, world, "Missing rule", "gpa_min", None, status="missing")
    ids["conflict"] = add_requirement(
        conn, world, "Conflict rule", "gpa_min", 3.0, status="conflict"
    )
    ids["expired"] = add_requirement(
        conn, world, "Expired rule", "gpa_min", 3.0, valid_until=TODAY - timedelta(days=1)
    )
    return ids


def save_profile(client, headers, profile=PROFILE):
    response = client.put("/profile", json=profile, headers=headers)
    assert response.status_code == 200, response.text


def report(client, headers, application, **params):
    response = client.get(
        "/applications/%d/eligibility" % application, params=params, headers=headers
    )
    assert response.status_code == 200, response.text
    return response.json()


def by_label(body):
    return {r["label"]: r for r in body["results"]}


# --- the report ---------------------------------------------------------------------------------


def test_every_requirement_has_an_outcome_rule_applicant_value_source_and_verification(
    client, me, world, requirements
):
    save_profile(client, me[1])
    body = report(client, me[1], world["application"])
    assert len(body["results"]) == 11 and body["summary"]["total"] == 11
    for result in body["results"]:
        assert result["outcome"] in ("met", "not_met", "pending", "unknown")
        assert result["rule"].strip()
        assert result["applicant_value"].strip()
        assert result["source"]["url"].startswith("https://") and result["source"]["title"].strip()
        assert result["source"]["tier"] in (1, 2, 3)
        assert result["verification"]["text"].strip()
        assert result["verification"]["status"] in (
            "verified",
            "unverified",
            "stale",
            "missing",
            "conflict",
        )
        assert result["explanation"].strip()


def test_outcomes_for_a_profile_with_every_kind_of_result(client, me, world, requirements):
    save_profile(client, me[1])
    results = by_label(report(client, me[1], world["application"]))
    outcomes = {label: r["outcome"] for label, r in results.items()}
    assert outcomes == {
        "Minimum GPA": "met",  # 4.5 of 5 is 3.6 of 4
        "IELTS": "not_met",  # 6.0 is below 6.5
        "Degree": "met",
        "GRE": "pending",  # planned, not taken
        "Work experience": "unknown",  # not in the profile
        "Documents": "unknown",  # not in the profile
        "Second GPA rule": "unknown",  # not verified
        "Stale rule": "unknown",
        "Missing rule": "unknown",
        "Conflict rule": "unknown",
        "Expired rule": "unknown",  # Verified, but valid_until was yesterday
    }
    gpa = results["Minimum GPA"]
    assert gpa["rule"] == "GPA at least 3.5 on the 4.0 scale"
    assert gpa["applicant_value"] == "4.5 on a 5-point scale (3.6 on the 4.0 scale)"
    assert gpa["compared_value"] == 3.6 and "converted from 4.5" in gpa["normalisation"]
    assert gpa["required"] == 3.5 and gpa["gap_reason"] is None
    assert gpa["source"] == {
        "url": "https://example.edu/admissions",
        "title": "Admissions page",
        "tier": 1,
    }
    assert gpa["verification"]["verified_at"] == str(TODAY - timedelta(days=30))
    assert "Verified on" in gpa["verification"]["text"]
    ielts = results["IELTS"]
    assert ielts["rule"] == "IELTS at least 6.5, no section below 6"
    assert ielts["applicant_value"] == "IELTS 6"


def test_unknown_is_never_merged_into_met(client, me, world, requirements):
    save_profile(client, me[1])
    body = report(client, me[1], world["application"])
    summary = body["summary"]
    outcomes = [r["outcome"] for r in body["results"]]
    assert (summary["met"], summary["not_met"], summary["pending"], summary["unknown"]) == (
        outcomes.count("met"),
        outcomes.count("not_met"),
        outcomes.count("pending"),
        outcomes.count("unknown"),
    )  # fmt: skip
    assert (summary["met"], summary["not_met"], summary["pending"], summary["unknown"]) == (
        2,
        1,
        1,
        7,
    )
    assert (
        summary["met"] + summary["not_met"] + summary["pending"] + summary["unknown"]
        == summary["total"]
    )
    assert summary["all_met"] is False
    # Whatever the profile says, a record that is not Verified today can only be Unknown.
    for result in body["results"]:
        if result["verification"]["status"] != "verified":
            assert result["outcome"] == "unknown"
            assert result["gap_reason"] == "record_" + result["verification"]["status"]


def test_an_expired_record_shows_stale_today_and_the_boundary_is_the_last_valid_day(
    client, conn, me, world, requirements
):
    save_profile(client, me[1])
    expired = by_label(report(client, me[1], world["application"]))["Expired rule"]
    assert expired["verification"]["status"] == "stale"
    assert "ended on 9 December 2026" in expired["verification"]["text"]

    conn.execute(
        "UPDATE requirements SET valid_until = %s WHERE id = %s", (TODAY, requirements["expired"])
    )
    on_last_day = by_label(report(client, me[1], world["application"]))["Expired rule"]
    assert (on_last_day["outcome"], on_last_day["verification"]["status"]) == ("met", "verified")

    app.dependency_overrides[get_today] = lambda: TODAY + timedelta(days=1)
    next_day = by_label(report(client, me[1], world["application"]))["Expired rule"]
    assert (next_day["outcome"], next_day["verification"]["status"]) == ("unknown", "stale")


def test_gaps_are_grouped_by_reason(client, me, world, requirements):
    save_profile(client, me[1])
    gaps = report(client, me[1], world["application"])["summary"]["gaps"]
    grouped = {g["reason"]: sorted(i["requirement_id"] for i in g["requirements"]) for g in gaps}
    assert grouped == {
        "requirement_not_met": [requirements["ielts"]],
        "planned_not_taken": [requirements["gre"]],
        "profile_value_missing": sorted([requirements["work"], requirements["documents"]]),
        "record_conflict": [requirements["conflict"]],
        "record_stale": sorted([requirements["stale"], requirements["expired"]]),
        "record_unverified": [requirements["unverified"]],
        "record_missing": [requirements["missing"]],
    }
    assert [g["reason"] for g in gaps] == list(grouped)  # the order: applicant first, then waiting
    assert all(g["title"] and g["action"] for g in gaps)
    assert sum(len(g["requirements"]) for g in gaps) == 9  # the two Met results are not gaps
    stale = next(g for g in gaps if g["reason"] == "record_stale")
    assert stale["outcome_counts"] == {"unknown": 2}


def test_without_a_profile_nothing_is_met_and_every_result_is_still_complete(
    client, me, world, requirements
):
    body = report(client, me[1], world["application"])
    assert body["profile_saved"] is False
    assert body["summary"]["met"] == 0 and body["summary"]["all_met"] is False
    gpa = by_label(body)["Minimum GPA"]
    assert (gpa["outcome"], gpa["applicant_value"], gpa["profile_has_value"]) == (
        "unknown", "Not in your profile yet.", False,
    )  # fmt: skip
    assert gpa["gap_reason"] == "profile_value_missing"
    for result in body["results"]:
        assert result["rule"] and result["applicant_value"] and result["verification"]["text"]
        assert result["source"]["url"]


def test_when_everything_is_met_the_summary_says_so(client, conn, me, world):
    add_requirement(conn, world, "Minimum GPA", "gpa_min", 3.0)
    add_requirement(conn, world, "Degree", "degree_required", ["bachelor", "master"])
    save_profile(client, me[1])
    summary = report(client, me[1], world["application"])["summary"]
    assert (summary["total"], summary["met"], summary["all_met"], summary["gaps"]) == (
        2,
        2,
        True,
        [],
    )


def test_a_programme_without_requirements_has_an_empty_report(client, me, world):
    save_profile(client, me[1])
    body = report(client, me[1], world["application"])
    assert body["results"] == [] and body["summary"]["total"] == 0
    assert body["summary"]["all_met"] is False  # nothing was checked, so nothing is confirmed


def test_the_pathway_filter(client, conn, me, world):
    add_requirement(conn, world, "Standard GPA", "gpa_min", 3.0)
    add_requirement(conn, world, "Fast-track GPA", "gpa_min", 3.8, pathway="Fast track")
    save_profile(client, me[1])
    both = report(client, me[1], world["application"])
    assert [r["pathway"] for r in both["results"]] == ["Fast track", "Standard entry"]
    only = report(client, me[1], world["application"], pathway="Standard entry")
    assert [r["label"] for r in only["results"]] == ["Standard GPA"]
    assert only["summary"]["total"] == 1


def test_the_report_follows_the_profile_and_the_records_without_being_stored(
    client, conn, me, world, requirements
):
    first = report(client, me[1], world["application"])
    assert by_label(first)["Degree"]["outcome"] == "unknown"
    save_profile(client, me[1])
    assert by_label(report(client, me[1], world["application"]))["Degree"]["outcome"] == "met"
    conn.execute(
        "UPDATE requirements SET value = %s WHERE id = %s",
        (Jsonb(["master"]), requirements["degree"]),
    )
    assert by_label(report(client, me[1], world["application"]))["Degree"]["outcome"] == "not_met"
    # The stored copy is written by PUT /profile only; the report itself writes nothing.
    count = conn.execute("SELECT count(*) AS n FROM eligibility_results").fetchone()["n"]
    report(client, me[1], world["application"])
    assert conn.execute("SELECT count(*) AS n FROM eligibility_results").fetchone()["n"] == count


# --- access ---------------------------------------------------------------------------------------


def test_only_the_owner_can_read_an_application(client, conn, me, world, requirements):
    _, other = user(conn, "other@example.com")
    path = "/applications/%d/eligibility" % world["application"]
    assert client.get(path, headers=other).status_code == 404  # not even revealed to exist
    assert client.get("/applications/999999/eligibility", headers=me[1]).status_code == 404
    assert client.get(path, headers=me[1]).status_code == 200


def test_an_administrator_and_a_visitor_are_refused(client, conn, me, world):
    _, admin = user(conn, "admin@example.com", "administrator")
    path = "/applications/%d/eligibility" % world["application"]
    assert client.get(path, headers=admin).status_code == 403
    assert client.get(path).status_code == 401
    assert client.get(path, headers={"Authorization": "Bearer nonsense"}).status_code == 401
    assert client.get("/applications/abc/eligibility", headers=me[1]).status_code == 422


# --- the OpenAPI contract -------------------------------------------------------------------------


def test_the_route_and_its_responses_are_in_the_openapi_schema(client):
    spec = client.get("/openapi.json").json()
    operation = spec["paths"]["/applications/{application_id}/eligibility"]["get"]
    assert {"200", "404", "422"} <= set(operation["responses"])
    assert {p["name"] for p in operation["parameters"]} == {"application_id", "pathway"}
    outcome = spec["components"]["schemas"]["RequirementResult"]["properties"]["outcome"]
    assert outcome["enum"] == ["met", "not_met", "pending", "unknown"]
    required = set(spec["components"]["schemas"]["RequirementResult"]["required"])
    assert {"rule", "applicant_value", "source", "verification", "outcome"} <= required


def test_responses_match_the_openapi_schema(client, me, world, requirements):
    spec = client.get("/openapi.json").json()
    schema = spec["paths"]["/applications/{application_id}/eligibility"]["get"]["responses"]["200"][
        "content"
    ]["application/json"]["schema"]
    for profile in (None, PROFILE):
        if profile:
            save_profile(client, me[1], profile)
        body = report(client, me[1], world["application"])
        jsonschema.validate(body, dict(schema, components=spec["components"]))
    broken = dict(body)
    broken["results"] = [{k: v for k, v in body["results"][0].items() if k != "rule"}]
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(broken, dict(schema, components=spec["components"]))
