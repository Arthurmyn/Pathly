"""The applications API (DIP-42): the shortlist, status changes that persist, and a checklist
that reflects the requirements and documents of the selected programme."""

from datetime import datetime, timezone

import jsonschema
import pytest

from app.domain.roadmap import STANDARD_DOCUMENTS
from test_eligibility_endpoint import (  # noqa: F401  (fixtures)
    PROFILE,
    TODAY,
    _one,
    add_requirement,
    client,
    me,
    requirements,
    save_profile,
    user,
    world,
)

STANDARD_KEYS = [key for key, _, _ in STANDARD_DOCUMENTS]
LONG_AGO = datetime(2020, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def second(conn, world):
    """Another programme of the same university, not yet in the applicant's shortlist."""
    return _one(
        conn,
        "INSERT INTO programmes (university_id, slug, name, level, field, language, format, "
        "official_url) SELECT university_id, 'example-msc-ai', 'MSc Artificial Intelligence', "
        "'master', 'AI', 'English', 'online', 'https://example.edu/ai' FROM programmes "
        "WHERE id = %s RETURNING id",
        (world["programme"],),
    )["id"]


def shortlist(client, headers, programme):
    response = client.post("/applications", json={"programme_id": programme}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def change(client, headers, application, status, expected=200):
    response = client.patch(
        "/applications/%d" % application, json={"status": status}, headers=headers
    )
    assert response.status_code == expected, response.text
    return response.json()


def checklist(client, headers, application, **params):
    response = client.get(
        "/applications/%d/checklist" % application, params=params, headers=headers
    )
    assert response.status_code == 200, response.text
    return response.json()


def tick(client, headers, application, key, done=True, expected=200):
    response = client.put(
        "/applications/%d/checklist/%s" % (application, key),
        json={"done": done},
        headers=headers,
    )
    assert response.status_code == expected, response.text
    return response.json()


# --- the shortlist --------------------------------------------------------------------------------


def test_shortlisting_a_programme_creates_an_application_with_eligibility_results(
    client, conn, me, world, second
):
    add_requirement(conn, {**world, "programme": second}, "Minimum GPA", "gpa_min", 3.0)
    body = shortlist(client, me[1], second)
    assert body["status"] == "shortlisted"
    assert body["next_statuses"] == ["preparing", "withdrawn"]
    assert body["programme"] == {
        "id": second,
        "slug": "example-msc-ai",
        "name": "MSc Artificial Intelligence",
        "level": "master",
        "university": "Example University",
        "country": "Kazakhstan",
        "official_url": "https://example.edu/ai",
    }
    results = conn.execute(
        "SELECT count(*) AS n FROM eligibility_results WHERE application_id = %s",
        (body["id"],),
    ).fetchone()["n"]
    assert results == 1
    assert client.get("/applications/%d" % body["id"], headers=me[1]).json() == body


def test_a_programme_is_shortlisted_once(client, me, world):
    response = client.post(
        "/applications", json={"programme_id": world["programme"]}, headers=me[1]
    )
    assert response.status_code == 409
    assert response.json()["detail"]["application_id"] == world["application"]


def test_another_applicant_can_shortlist_the_same_programme(client, conn, world):
    _, other = user(conn, "other@example.com")
    assert shortlist(client, other, world["programme"])["id"] != world["application"]


@pytest.mark.parametrize(
    "body, expected",
    [
        ({"programme_id": 999999}, 404),
        ({"programme_id": 0}, 422),
        ({"programme_id": "x"}, 422),
        ({}, 422),
        (
            {"programme_id": 1, "status": "accepted"},
            422,
        ),  # the status starts as shortlisted
    ],
)
def test_invalid_shortlist_requests(client, me, world, body, expected):
    assert client.post("/applications", json=body, headers=me[1]).status_code == expected


def test_the_list_is_newest_first_and_filters_by_status(client, me, world, second):
    created = shortlist(client, me[1], second)
    listed = client.get("/applications", headers=me[1]).json()
    assert [a["id"] for a in listed] == [created["id"], world["application"]]
    change(client, me[1], world["application"], "preparing")

    def ids(*statuses):
        response = client.get("/applications", params={"status": list(statuses)}, headers=me[1])
        assert response.status_code == 200, response.text
        return [a["id"] for a in response.json()]

    assert ids("shortlisted") == [created["id"]]
    assert ids("preparing") == [world["application"]]
    assert ids("shortlisted", "preparing") == [created["id"], world["application"]]
    assert ids("enrolled") == []
    response = client.get("/applications", params={"status": "bogus"}, headers=me[1])
    assert response.status_code == 422


def test_the_list_shows_only_the_applicants_own_applications(client, conn, world):
    _, other = user(conn, "other@example.com")
    assert client.get("/applications", headers=other).json() == []


def test_deleting_removes_the_application_with_its_ticks_and_results(
    client, conn, me, world, requirements
):
    application = world["application"]
    tick(client, me[1], application, "doc-cv")
    save_profile(client, me[1])
    response = client.delete("/applications/%d" % application, headers=me[1])
    assert response.status_code == 204 and response.content == b""
    for table in ("application_checklist_ticks", "eligibility_results"):
        left = conn.execute(
            "SELECT count(*) AS n FROM %s WHERE application_id = %%s" % table,
            (application,),
        ).fetchone()["n"]
        assert left == 0, table
    assert client.get("/applications/%d" % application, headers=me[1]).status_code == 404
    assert client.delete("/applications/%d" % application, headers=me[1]).status_code == 404
    shortlist(client, me[1], world["programme"])  # and it can be shortlisted again


# --- status changes -------------------------------------------------------------------------------


def test_status_changes_persist_through_the_whole_journey(client, conn, me, world):
    application = world["application"]
    for status in ("preparing", "submitted", "accepted", "enrolled"):
        conn.execute(
            "UPDATE applications SET status_changed_at = %s WHERE id = %s",
            (LONG_AGO, application),
        )
        body = change(client, me[1], application, status)
        assert body["status"] == status
        reread = client.get("/applications/%d" % application, headers=me[1]).json()
        assert reread["status"] == status
        assert datetime.fromisoformat(reread["status_changed_at"]) > LONG_AGO
        stored = conn.execute(
            "SELECT status FROM applications WHERE id = %s", (application,)
        ).fetchone()["status"]
        assert stored == status
    assert reread["next_statuses"] == []


def test_a_forbidden_change_is_409_and_changes_nothing(client, conn, me, world):
    application = world["application"]
    response = client.patch(
        "/applications/%d" % application, json={"status": "accepted"}, headers=me[1]
    )
    assert response.status_code == 409
    assert "shortlisted cannot become accepted" in response.json()["detail"]
    assert client.get("/applications/%d" % application, headers=me[1]).json()["status"] == (
        "shortlisted"
    )


def test_asking_for_the_current_status_changes_nothing(client, conn, me, world):
    application = world["application"]
    conn.execute(
        "UPDATE applications SET status_changed_at = %s WHERE id = %s",
        (LONG_AGO, application),
    )
    body = change(client, me[1], application, "shortlisted")
    assert datetime.fromisoformat(body["status_changed_at"]) == LONG_AGO


def test_a_withdrawn_or_rejected_application_can_be_shortlisted_again(client, me, world):
    application = world["application"]
    change(client, me[1], application, "withdrawn")
    change(client, me[1], application, "preparing", expected=409)
    change(client, me[1], application, "shortlisted")
    for status in ("preparing", "submitted", "rejected", "shortlisted"):
        change(client, me[1], application, status)


@pytest.mark.parametrize(
    "body", [{"status": "bogus"}, {}, {"status": "preparing", "enrolled": True}]
)
def test_invalid_status_bodies_are_422(client, me, world, body):
    path = "/applications/%d" % world["application"]
    assert client.patch(path, json=body, headers=me[1]).status_code == 422


# --- the checklist --------------------------------------------------------------------------------


def test_the_checklist_reflects_every_requirement_and_document_of_the_programme(
    client, me, world, requirements
):
    body = checklist(client, me[1], world["application"])
    items = {i["key"]: i for i in body["items"]}
    expected_requirements = {"req-%d" % rid for name, rid in requirements.items()}
    assert set(items) == expected_requirements | set(STANDARD_KEYS)
    assert (body["total"], body["done"]) == (len(items), 0)
    assert body["programme_id"] == world["programme"]

    documents = items["req-%d" % requirements["documents"]]
    assert (documents["kind"], documents["requirement_kind"]) == (
        "document",
        "documents_ready",
    )
    gpa = items["req-%d" % requirements["gpa"]]
    assert gpa["kind"] == "requirement" and gpa["label"] == "Minimum GPA"
    assert gpa["detail"] and gpa["verification"]
    assert gpa["source_url"] == "https://example.edu/admissions"
    assert gpa["pathway"] == "Standard entry"
    # Requirements first, then the programme's documents, then the standard documents.
    kinds = [i["kind"] for i in body["items"]]
    assert kinds.index("document") == len(requirements) - 1
    assert [i["key"] for i in body["items"]][-len(STANDARD_KEYS) :] == STANDARD_KEYS


def test_records_that_are_not_verified_today_are_marked_to_verify(client, me, world, requirements):
    items = {i["key"]: i for i in checklist(client, me[1], world["application"])["items"]}
    to_verify = {name for name, rid in requirements.items() if items["req-%d" % rid]["to_verify"]}
    assert to_verify == {"unverified", "stale", "missing", "conflict", "expired"}
    assert items["req-%d" % requirements["expired"]]["data_status"] == "stale"
    assert items["req-%d" % requirements["conflict"]]["data_status"] == "conflict"
    assert not any(items[k]["to_verify"] for k in STANDARD_KEYS)


def test_the_checklist_follows_the_programme_requirements(client, conn, me, world, requirements):
    application = world["application"]
    before = checklist(client, me[1], application)["total"]
    added = add_requirement(conn, world, "Portfolio", "documents_ready", True)
    after = {i["key"]: i for i in checklist(client, me[1], application)["items"]}
    assert len(after) == before + 1 and after["req-%d" % added]["kind"] == "document"
    conn.execute("DELETE FROM requirements WHERE id = %s", (requirements["gre"],))
    assert "req-%d" % requirements["gre"] not in {
        i["key"] for i in checklist(client, me[1], application)["items"]
    }


def test_ticks_persist_and_can_be_undone(client, conn, me, world, requirements):
    application, key = world["application"], "req-%d" % requirements["ielts"]
    item = tick(client, me[1], application, key)
    assert item["done"] is True and item["done_at"]
    first = item["done_at"]
    assert tick(client, me[1], application, key)["done_at"] == first  # ticking twice is harmless
    tick(client, me[1], application, "doc-passport")
    body = checklist(client, me[1], application)
    assert body["done"] == 2
    assert {i["key"] for i in body["items"] if i["done"]} == {key, "doc-passport"}

    assert tick(client, me[1], application, key, done=False)["done"] is False
    assert tick(client, me[1], application, key, done=False)["done"] is False
    assert checklist(client, me[1], application)["done"] == 1
    stored = conn.execute(
        "SELECT item_key FROM application_checklist_ticks WHERE application_id = %s",
        (application,),
    ).fetchall()
    assert [r["item_key"] for r in stored] == ["doc-passport"]


@pytest.mark.parametrize("key", ["req-999999", "doc-unknown", "nonsense"])
def test_only_items_on_the_checklist_can_be_ticked(client, me, world, requirements, key):
    tick(client, me[1], world["application"], key, expected=404)


def test_a_requirement_of_another_programme_cannot_be_ticked(client, conn, me, world, second):
    foreign = add_requirement(conn, {**world, "programme": second}, "Minimum GPA", "gpa_min", 3.0)
    tick(client, me[1], world["application"], "req-%d" % foreign, expected=404)


def test_a_tick_on_a_removed_requirement_no_longer_counts(client, conn, me, world, requirements):
    application, key = world["application"], "req-%d" % requirements["gre"]
    tick(client, me[1], application, key)
    conn.execute("DELETE FROM requirements WHERE id = %s", (requirements["gre"],))
    assert checklist(client, me[1], application)["done"] == 0


def test_the_pathway_filter(client, conn, me, world, requirements):
    foundation = add_requirement(
        conn, world, "Foundation GPA", "gpa_min", 2.5, pathway="Foundation year"
    )
    body = checklist(client, me[1], world["application"], pathway="Foundation year")
    assert body["pathway"] == "Foundation year"
    assert [i["key"] for i in body["items"]] == ["req-%d" % foundation] + STANDARD_KEYS
    tick(client, me[1], world["application"], "req-%d" % foundation)  # any pathway can be ticked


def test_bad_tick_bodies_are_422(client, me, world):
    path = "/applications/%d/checklist/doc-cv" % world["application"]
    for body in ({}, {"done": "maybe"}, {"done": True, "when": "now"}):
        assert client.put(path, json=body, headers=me[1]).status_code == 422


# --- access ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "method, suffix, body",
    [
        ("GET", "", None),
        ("PATCH", "", {"status": "preparing"}),
        ("DELETE", "", None),
        ("GET", "/checklist", None),
        ("PUT", "/checklist/doc-cv", {"done": True}),
    ],
)
def test_another_applicants_application_is_not_found(client, conn, me, world, method, suffix, body):
    _, other = user(conn, "other@example.com")
    path = "/applications/%d%s" % (world["application"], suffix)
    assert client.request(method, path, json=body, headers=other).status_code == 404
    missing = "/applications/999999%s" % suffix
    assert client.request(method, missing, json=body, headers=me[1]).status_code == 404
    assert (
        client.get("/applications/%d" % world["application"], headers=me[1]).json()["status"]
        == "shortlisted"
    )


def test_an_administrator_and_a_visitor_are_refused(client, conn, world):
    _, admin = user(conn, "admin@example.com", "administrator")
    for method, path in (("GET", "/applications"), ("POST", "/applications")):
        assert client.request(method, path, headers=admin).status_code == 403
        assert client.request(method, path).status_code == 401


# --- the OpenAPI contract -------------------------------------------------------------------------


def _schema(spec, path, method, code):
    schema = spec["paths"][path][method]["responses"][code]["content"]["application/json"]
    return dict(schema["schema"], components=spec["components"])


def test_the_routes_are_in_the_openapi_schema(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert {"post", "get"} <= set(paths["/applications"])
    assert {"get", "patch", "delete"} <= set(paths["/applications/{application_id}"])
    assert {"201", "404", "409", "422"} <= set(paths["/applications"]["post"]["responses"])
    assert {"200", "404", "409", "422"} <= set(
        paths["/applications/{application_id}"]["patch"]["responses"]
    )
    assert "get" in paths["/applications/{application_id}/checklist"]
    assert "put" in paths["/applications/{application_id}/checklist/{item_key}"]


def test_responses_match_the_openapi_schema(client, me, world, requirements, second):
    spec = client.get("/openapi.json").json()
    created = shortlist(client, me[1], second)
    jsonschema.validate(created, _schema(spec, "/applications", "post", "201"))
    listed = client.get("/applications", headers=me[1]).json()
    jsonschema.validate(listed, _schema(spec, "/applications", "get", "200"))
    changed = change(client, me[1], world["application"], "preparing")
    jsonschema.validate(changed, _schema(spec, "/applications/{application_id}", "patch", "200"))
    body = checklist(client, me[1], world["application"])
    jsonschema.validate(
        body, _schema(spec, "/applications/{application_id}/checklist", "get", "200")
    )
    item = tick(client, me[1], world["application"], "doc-cv")
    jsonschema.validate(
        item,
        _schema(spec, "/applications/{application_id}/checklist/{item_key}", "put", "200"),
    )
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(
            dict(changed, status="bogus"),
            _schema(spec, "/applications/{application_id}", "patch", "200"),
        )
