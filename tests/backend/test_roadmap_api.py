"""GET /applications/{id}/roadmap and PATCH /roadmap/tasks/{id}: versions, completed tasks kept,
and recomputation when the profile, a task or a requirement status changes (DIP-41)."""

from datetime import date, timedelta

import jsonschema
import pytest

from app.main import app
from test_eligibility_endpoint import (  # noqa: F401  (fixtures)
    PROFILE,
    TODAY,
    _one,
    client,
    me,
    requirements,
    save_profile,
    user,
    world,
)

BETTER_IELTS = {
    **PROFILE,
    "language_tests": [
        {
            "test": "ielts",
            "score": 7.0,
            "sections": {"listening": 7.0, "reading": 7.0, "writing": 7.0, "speaking": 7.0},
        }
    ],
}


def add_deadline(conn, world, kind="application", days=100, status="verified"):
    return _one(
        conn,
        "INSERT INTO deadlines (programme_id, source_id, kind, label, operator, due_date, "
        "pathway, status, verified_at, valid_until) "
        "VALUES (%s, %s, %s, 'Apply by', 'lte', %s, 'Standard entry', %s, %s, %s) RETURNING id",
        (
            world["programme"],
            world["tier1"],
            kind,
            TODAY + timedelta(days=days),
            status,
            TODAY - timedelta(days=5),
            TODAY + timedelta(days=days + 30),
        ),
    )["id"]


def roadmap(client, headers, application):
    response = client.get("/applications/%d/roadmap" % application, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def by_key(body):
    return {t["key"]: t for t in body["tasks"]}


def mark(client, headers, task_id, done=True):
    response = client.patch("/roadmap/tasks/%d" % task_id, json={"done": done}, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def versions(conn, application):
    return [
        (r["version"], r["is_current"])
        for r in conn.execute(
            "SELECT version, is_current FROM roadmaps WHERE application_id = %s ORDER BY version",
            (application,),
        ).fetchall()
    ]


@pytest.fixture
def planned(client, conn, me, world, requirements):
    """A saved profile, a verified deadline and a first read of the roadmap."""
    add_deadline(conn, world)
    save_profile(client, me[1], PROFILE)
    return roadmap(client, me[1], world["application"])


# --- reading ----------------------------------------------------------------------------------


def test_the_first_read_creates_version_one_with_dated_tasks_and_dependencies(
    client, me, world, planned, requirements
):
    assert planned["version"] == 1
    assert planned["application_id"] == world["application"]
    assert planned["deadline_id"] is not None
    submit = by_key(planned)["submit"]
    counted = date.fromisoformat(submit["due_date"]) + timedelta(days=submit["offset_days"])
    assert planned["deadline_date"] == counted.isoformat()
    assert planned["total"] == len(planned["tasks"]) > 0
    assert planned["done"] == 0
    tasks = by_key(planned)
    ielts = "req-%d-take" % requirements["ielts"]
    assert tasks[ielts]["due_date"] is not None and tasks[ielts]["date_status"] == "dated"
    assert tasks[ielts]["gap_requirement_id"] == requirements["ielts"]
    send = tasks["req-%d-send" % requirements["ielts"]]
    assert tasks[ielts]["id"] in send["depends_on"]
    assert set(tasks["submit"]["depends_on"]) - {t["id"] for t in planned["tasks"]} == set()
    assert not any(t["done"] or t["kept"] for t in planned["tasks"])


def test_without_a_verified_deadline_no_date_is_invented(client, me, world, requirements):
    save_profile(client, me[1], PROFILE)
    body = roadmap(client, me[1], world["application"])
    assert body["deadline_id"] is None and body["deadline_date"] is None
    assert all(t["due_date"] is None and t["date_status"] == "to_verify" for t in body["tasks"])


def test_reading_again_changes_nothing(client, conn, me, world, planned):
    assert roadmap(client, me[1], world["application"]) == planned
    assert versions(conn, world["application"]) == [(1, True)]


# --- tasks ------------------------------------------------------------------------------------


def test_marking_a_task_done_and_undone(client, conn, me, world, planned):
    task = by_key(planned)["doc-cv"]
    changed = mark(client, me[1], task["id"])
    assert changed["task"]["done"] is True and changed["task"]["id"] == task["id"]
    assert changed["version"] == 1
    body = roadmap(client, me[1], world["application"])
    assert body["done"] == 1 and by_key(body)["doc-cv"]["done"] is True
    assert mark(client, me[1], task["id"], done=False)["task"]["done"] is False
    assert roadmap(client, me[1], world["application"])["done"] == 0
    assert versions(conn, world["application"]) == [(1, True)]  # a flag is not a new plan


def test_a_task_of_another_applicant_is_a_404(client, conn, me, world, planned):
    _, other = user(conn, "other@example.com")
    task = by_key(planned)["doc-cv"]
    response = client.patch("/roadmap/tasks/%d" % task["id"], json={"done": True}, headers=other)
    assert response.status_code == 404
    assert (
        client.patch("/roadmap/tasks/999999", json={"done": True}, headers=me[1]).status_code == 404
    )
    assert roadmap(client, me[1], world["application"])["done"] == 0


def test_the_patch_body_is_validated(client, me, planned):
    task = by_key(planned)["doc-cv"]
    for body in ({}, {"done": "maybe"}, {"done": None}):
        response = client.patch("/roadmap/tasks/%d" % task["id"], json=body, headers=me[1])
        assert response.status_code == 422


# --- recomputation: the profile ---------------------------------------------------------------


def test_a_profile_that_changes_the_plan_makes_a_new_version_and_keeps_done_tasks(
    client, conn, me, world, planned, requirements
):
    tasks = by_key(planned)
    register = tasks["req-%d-register" % requirements["ielts"]]
    cv = tasks["doc-cv"]
    mark(client, me[1], register["id"])
    mark(client, me[1], cv["id"])

    save_profile(client, me[1], BETTER_IELTS)  # the IELTS gap is closed

    body = roadmap(client, me[1], world["application"])
    assert body["version"] == 2
    new = by_key(body)
    assert "req-%d-take" % requirements["ielts"] not in new  # no longer asked for
    assert new["doc-cv"]["done"] is True  # still in the plan, still done
    assert new["doc-cv"]["kept"] is False
    kept = new["req-%d-register" % requirements["ielts"]]  # done, but the plan dropped it
    assert kept["done"] is True and kept["kept"] is True and kept["depends_on"] == []
    assert body["done"] == 2
    assert versions(conn, world["application"]) == [(1, False), (2, True)]


def test_the_old_version_is_left_as_it_was(client, conn, me, world, planned, requirements):
    before = conn.execute(
        "SELECT id, key, title, done FROM roadmap_tasks WHERE roadmap_id = %s ORDER BY id",
        (planned["roadmap_id"],),
    ).fetchall()
    save_profile(client, me[1], BETTER_IELTS)
    after = conn.execute(
        "SELECT id, key, title, done FROM roadmap_tasks WHERE roadmap_id = %s ORDER BY id",
        (planned["roadmap_id"],),
    ).fetchall()
    assert before == after and len(before) == planned["total"]


def test_a_profile_change_that_does_not_matter_makes_no_new_version(
    client, conn, me, world, planned
):
    save_profile(client, me[1], {**PROFILE, "field": "Another field"})
    assert roadmap(client, me[1], world["application"])["version"] == 1
    assert versions(conn, world["application"]) == [(1, True)]


def test_saving_a_profile_does_not_create_a_roadmap_nobody_asked_for(
    client, conn, me, world, requirements
):
    save_profile(client, me[1], PROFILE)
    assert conn.execute("SELECT count(*) AS n FROM roadmaps").fetchone()["n"] == 0


def test_a_kept_task_that_comes_back_is_an_ordinary_done_task_again(
    client, conn, me, world, planned, requirements
):
    register = by_key(planned)["req-%d-register" % requirements["ielts"]]
    mark(client, me[1], register["id"])
    save_profile(client, me[1], BETTER_IELTS)
    save_profile(client, me[1], PROFILE)  # the gap is back
    body = roadmap(client, me[1], world["application"])
    assert body["version"] == 3
    again = by_key(body)["req-%d-register" % requirements["ielts"]]
    assert again["done"] is True and again["kept"] is False
    assert versions(conn, world["application"]) == [(1, False), (2, False), (3, True)]


# --- recomputation: a requirement status ------------------------------------------------------


def test_a_status_change_of_a_requirement_recomputes_the_roadmaps_of_its_programme(
    client, conn, me, world, planned, requirements
):
    verify = by_key(planned)["req-%d-verify" % requirements["stale"]]  # a Stale record
    mark(client, me[1], verify["id"])
    _, admin = user(conn, "admin@example.com", "administrator")

    response = client.patch(
        "/admin/requirements/%d/status" % requirements["stale"],
        json={"status": "verified"},
        headers=admin,
    )
    assert response.status_code == 200, response.text

    body = roadmap(client, me[1], world["application"])
    assert body["version"] == 2
    task = by_key(body)["req-%d-verify" % requirements["stale"]]
    assert task["done"] is True and task["kept"] is True  # nothing left to verify, work kept


def test_a_refused_status_change_leaves_the_roadmap_alone(
    client, conn, me, world, planned, requirements
):
    _, admin = user(conn, "admin@example.com", "administrator")
    response = client.patch(
        "/admin/requirements/%d/status" % requirements["stale"],
        json={"status": "conflict"},  # a conflict needs a note
        headers=admin,
    )
    assert response.status_code == 409
    assert roadmap(client, me[1], world["application"])["version"] == 1


def test_another_programmes_requirement_does_not_touch_this_roadmap(
    client, conn, me, world, planned
):
    other = _one(
        conn,
        "INSERT INTO programmes (university_id, slug, name, level, field, language, format, "
        "official_url) SELECT university_id, 'other', 'Other', 'master', 'Data', 'English', "
        "'on_campus', 'https://example.edu/o' FROM programmes WHERE id = %s RETURNING id",
        (world["programme"],),
    )["id"]
    req = _one(
        conn,
        "INSERT INTO requirements (programme_id, source_id, kind, label, operator, value, "
        "pathway, status) VALUES (%s, %s, 'gpa_min', 'GPA', 'gte', '3.0', 'Standard entry', "
        "'unverified') RETURNING id",
        (other, world["tier2"]),
    )["id"]
    _, admin = user(conn, "admin@example.com", "administrator")
    client.patch(
        "/admin/requirements/%d/status" % req, json={"status": "unverified"}, headers=admin
    )
    assert versions(conn, world["application"]) == [(1, True)]


# --- a task of an old version, a kept task ----------------------------------------------------


def test_a_task_of_an_older_version_is_a_409(client, me, world, planned):
    old = by_key(planned)["doc-cv"]
    save_profile(client, me[1], BETTER_IELTS)  # a new version; the old task id is no longer current
    response = client.patch("/roadmap/tasks/%d" % old["id"], json={"done": True}, headers=me[1])
    assert response.status_code == 409


def test_a_kept_task_cannot_be_changed(client, me, world, planned, requirements):
    register = by_key(planned)["req-%d-register" % requirements["ielts"]]
    mark(client, me[1], register["id"])
    save_profile(client, me[1], BETTER_IELTS)
    kept = by_key(roadmap(client, me[1], world["application"]))[
        "req-%d-register" % requirements["ielts"]
    ]
    response = client.patch("/roadmap/tasks/%d" % kept["id"], json={"done": False}, headers=me[1])
    assert response.status_code == 409


# --- access and the contract ------------------------------------------------------------------


def test_only_the_owner_applicant_can_read_a_roadmap(client, conn, me, world, planned):
    _, other = user(conn, "other@example.com")
    _, admin = user(conn, "admin@example.com", "administrator")
    path = "/applications/%d/roadmap" % world["application"]
    assert client.get(path, headers=other).status_code == 404
    assert client.get("/applications/999999/roadmap", headers=me[1]).status_code == 404
    assert client.get(path, headers=admin).status_code == 403
    assert client.get(path).status_code == 401
    assert client.get("/applications/abc/roadmap", headers=me[1]).status_code == 422


def _check(schema_name, body):
    spec = app.openapi()
    schema = {"$ref": "#/components/schemas/" + schema_name, "components": spec["components"]}
    jsonschema.validate(body, schema)


def test_responses_match_the_openapi_schema(client, me, world, planned):
    paths = app.openapi()["paths"]
    assert "/applications/{application_id}/roadmap" in paths
    assert "/roadmap/tasks/{task_id}" in paths
    _check("RoadmapOut", planned)
    _check("TaskChanged", mark(client, me[1], by_key(planned)["doc-cv"]["id"]))
