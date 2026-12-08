"""Administrator API: verification queues and status changes (DIP-33)."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.db import get_conn
from app.main import app
from app.routers.admin import get_today
from app.security import create_access_token
from test_auth import SECRET, make_settings
from test_verification_service import (  # noqa: F401  (ids is a fixture)
    NOTE,
    TODAY,
    add_requirement,
    add_source,
    ids,
    log_rows,
    stored,
)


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


def headers(user_id, role):
    return {"Authorization": "Bearer " + create_access_token(user_id, role, SECRET, 30)}


@pytest.fixture
def admin(ids):
    return headers(ids["admin"], "administrator")


def queue(client, admin, *statuses, **params):
    params = dict(params, status=list(statuses))
    response = client.get("/admin/queue", params=params, headers=admin)
    assert response.status_code == 200, response.text
    return response.json()


def change(client, admin, requirement, status, **body):
    return client.patch(
        "/admin/requirements/%d/status" % requirement,
        json=dict(body, status=status),
        headers=admin,
    )


# --- GET /admin/queue -----------------------------------------------------------------------------


def test_the_queue_lists_every_record_that_is_not_usable_conflicts_first(client, conn, ids, admin):
    verified = add_requirement(conn, ids, "verified")
    names = ("unverified", "missing", "stale", "conflict")
    waiting = {s: add_requirement(conn, ids, s) for s in names}

    body = queue(client, admin)
    assert [(i["status"], i["requirement_id"]) for i in body["items"]] == [
        ("conflict", waiting["conflict"]),
        ("stale", waiting["stale"]),
        ("missing", waiting["missing"]),
        ("unverified", waiting["unverified"]),
    ]
    assert body["counts"] == {"conflict": 1, "stale": 1, "missing": 1, "unverified": 1}
    assert body["total"] == 4
    assert verified not in [i["requirement_id"] for i in body["items"]]


def test_each_item_carries_what_the_reviewer_needs(client, conn, ids, admin):
    requirement = add_requirement(conn, ids, "conflict")
    item = queue(client, admin)["items"][0]
    assert item["requirement_id"] == requirement
    assert item["programme_slug"] == "example-msc-data-science"
    assert item["university"] == "Example University"
    assert (item["kind"], item["label"], item["pathway"]) == (
        "gpa_min",
        "Minimum GPA",
        "Standard entry",
    )
    assert item["conflict_note"] == NOTE and item["value"] == 3.0
    assert item["source"]["tier"] == 1 and item["source"]["url"].startswith("https://")
    assert item["source_changed"] is False


@pytest.mark.parametrize("queue_name", ["stale", "missing", "unverified", "conflict"])
def test_the_queue_can_be_filtered_by_each_status(client, conn, ids, admin, queue_name):
    for status in ("stale", "missing", "unverified", "conflict"):
        add_requirement(conn, ids, status)
    body = queue(client, admin, queue_name)
    assert [i["status"] for i in body["items"]] == [queue_name]
    assert body["total"] == 1
    assert sum(body["counts"].values()) == 4  # the counts ignore the filter


def test_several_queues_can_be_requested_at_once(client, conn, ids, admin):
    for status in ("stale", "missing", "unverified", "conflict"):
        add_requirement(conn, ids, status)
    body = queue(client, admin, "stale", "conflict")
    assert [i["status"] for i in body["items"]] == ["conflict", "stale"]


@pytest.mark.parametrize("bad", ["verified", "pending", "Stale"])
def test_an_unknown_filter_is_rejected(client, admin, bad):
    assert client.get("/admin/queue", params={"status": bad}, headers=admin).status_code == 422


def test_the_queue_pages_with_limit_and_offset(client, conn, ids, admin):
    created = [add_requirement(conn, ids, "unverified") for _ in range(3)]
    first = queue(client, admin, limit=2)
    second = queue(client, admin, limit=2, offset=2)
    assert first["total"] == 3
    assert [i["requirement_id"] for i in first["items"] + second["items"]] == created
    assert client.get("/admin/queue?limit=0", headers=admin).status_code == 422


def test_a_verified_record_past_its_date_is_already_in_the_stale_queue(client, conn, ids, admin):
    expired = add_requirement(conn, ids, "verified")
    conn.execute(
        "UPDATE requirements SET valid_until = %s WHERE id = %s",
        (TODAY - timedelta(days=1), expired),
    )
    on_last_day = add_requirement(conn, ids, "verified")
    conn.execute("UPDATE requirements SET valid_until = %s WHERE id = %s", (TODAY, on_last_day))

    items = queue(client, admin, "stale")["items"]
    assert [i["requirement_id"] for i in items] == [expired]  # valid_until itself is still valid
    assert items[0]["stored_status"] == "verified"


def test_a_verified_record_without_a_tier_1_source_is_in_the_unverified_queue(
    client, conn, ids, admin
):
    requirement = add_requirement(conn, ids, "verified", source=ids["tier2"])
    item = queue(client, admin, "unverified")["items"][0]
    assert (item["requirement_id"], item["status"]) == (requirement, "unverified")


def test_a_changed_source_page_is_flagged(client, conn, ids, admin):
    requirement = add_requirement(conn, ids, "unverified")
    conn.execute("UPDATE requirements SET source_changed_at = now() WHERE id = %s", (requirement,))
    assert queue(client, admin)["items"][0]["source_changed"] is True


# --- PATCH /admin/requirements/{id}/status: the life cycle ----------------------------------------


def test_an_administrator_moves_a_record_through_its_whole_life_cycle(client, conn, ids, admin):
    requirement = add_requirement(conn, ids, "missing")
    steps = [
        ("unverified", {"value": 3.5}, "unverified"),
        ("verified", {"valid_until": str(TODAY + timedelta(days=90))}, None),
        ("stale", {}, "stale"),
        ("conflict", {"note": NOTE}, "conflict"),
        ("verified", {}, None),
        ("unverified", {}, "unverified"),
        ("missing", {}, "missing"),
    ]
    previous = "missing"
    for target, body, queue_name in steps:
        response = change(client, admin, requirement, target, **body)
        assert response.status_code == 200, (target, response.text)
        result = response.json()
        assert (result["from_status"], result["to_status"]) == (previous, target)
        assert result["admin_id"] == ids["admin"] and result["requirement_id"] == requirement
        assert stored(conn, requirement)["status"] == target
        listed = [i["status"] for i in queue(client, admin)["items"]]
        assert listed == ([queue_name] if queue_name else [])
        previous = target

    history = client.get("/admin/requirements/%d/log" % requirement, headers=admin).json()
    assert [(e["from_status"], e["to_status"]) for e in history] == [
        ("missing", "unverified"),
        ("unverified", "verified"),
        ("verified", "stale"),
        ("stale", "conflict"),
        ("conflict", "verified"),
        ("verified", "unverified"),
        ("unverified", "missing"),
    ]
    assert all(e["admin_id"] == ids["admin"] and e["actor"] == "administrator" for e in history)
    assert all(e["admin_email"] == "admin@example.com" for e in history)
    assert history[3]["note"] == NOTE


def test_verifying_sets_the_dates_and_the_response_shows_them(client, conn, ids, admin):
    requirement = add_requirement(conn, ids, "unverified")
    result = change(client, admin, requirement, "verified").json()
    assert result["verified_at"] == str(TODAY)
    assert result["valid_until"] == str(TODAY + timedelta(days=180))
    given = change(client, admin, requirement, "verified", valid_until="2027-06-30").json()
    assert given["valid_until"] == "2027-06-30"  # re-verification moves the dates on


def test_every_change_appears_in_the_log_with_its_note_and_time(client, conn, ids, admin):
    requirement = add_requirement(conn, ids, "unverified")
    assert change(client, admin, requirement, "conflict", note="  " + NOTE + " ").status_code == 200
    rows = log_rows(conn, requirement)
    assert len(rows) == 1
    assert (rows[0]["admin_id"], rows[0]["from_status"], rows[0]["to_status"]) == (
        ids["admin"],
        "unverified",
        "conflict",
    )
    assert rows[0]["note"] == NOTE and rows[0]["at"] is not None


# --- PATCH: refused changes -----------------------------------------------------------------------


@pytest.mark.parametrize(
    "current, target, body",
    [
        ("missing", "verified", {}),  # not an allowed transition
        ("verified", "missing", {}),
        ("stale", "stale", {}),  # same status does nothing
        ("unverified", "conflict", {}),  # a conflict needs a note
        ("unverified", "conflict", {"note": "   "}),
        ("missing", "unverified", {}),  # leaving Missing needs a value
        ("missing", "unverified", {"value": None}),
        ("unverified", "verified", {"value": 4.0}),  # a value can only be entered as Unverified
        ("unverified", "verified", {"valid_until": str(TODAY - timedelta(days=1))}),
        ("unverified", "conflict", {"note": NOTE, "valid_until": "2027-06-30"}),
    ],
)
def test_a_refused_change_is_409_and_writes_nothing(
    client, conn, ids, admin, current, target, body
):
    requirement = add_requirement(conn, ids, current)
    before = stored(conn, requirement)
    response = change(client, admin, requirement, target, **body)
    assert response.status_code == 409, response.text
    assert response.json()["detail"]
    assert stored(conn, requirement) == before
    assert log_rows(conn, requirement) == []


def test_only_a_tier_1_source_can_make_a_record_verified(client, conn, ids, admin):
    requirement = add_requirement(conn, ids, "unverified", source=ids["tier2"])
    assert change(client, admin, requirement, "verified").status_code == 409
    assert stored(conn, requirement)["status"] == "unverified"


def test_a_requirement_that_does_not_exist_is_404(client, admin):
    assert change(client, admin, 999999, "unverified").status_code == 404
    assert client.get("/admin/requirements/999999/log", headers=admin).status_code == 404


@pytest.mark.parametrize(
    "body", [{"status": "excellent"}, {}, {"status": "verified", "valid_until": "soon"}]
)
def test_an_invalid_body_is_422_without_an_effect(client, conn, ids, admin, body):
    requirement = add_requirement(conn, ids, "unverified")
    response = client.patch("/admin/requirements/%d/status" % requirement, json=body, headers=admin)
    assert response.status_code == 422
    assert log_rows(conn, requirement) == []


# --- who may call it ------------------------------------------------------------------------------


def test_an_applicant_cannot_use_the_queue_or_change_a_status(client, conn, ids):
    applicant = headers(ids["applicant"], "applicant")
    requirement = add_requirement(conn, ids, "unverified")
    assert client.get("/admin/queue", headers=applicant).status_code == 403
    assert change(client, applicant, requirement, "conflict", note=NOTE).status_code == 403
    log = client.get("/admin/requirements/%d/log" % requirement, headers=applicant)
    assert log.status_code == 403
    assert stored(conn, requirement)["status"] == "unverified"
    assert log_rows(conn, requirement) == []


def test_without_a_token_nothing_is_allowed(client, conn, ids):
    requirement = add_requirement(conn, ids, "unverified")
    assert client.get("/admin/queue").status_code == 401
    patch = client.patch("/admin/requirements/%d/status" % requirement, json={"status": "missing"})
    assert patch.status_code == 401
    assert log_rows(conn, requirement) == []


def test_the_log_is_written_for_the_account_in_the_token(client, conn, ids):
    other = conn.execute(
        "INSERT INTO users (email, role) VALUES ('second@example.com', 'administrator') "
        "RETURNING id"
    ).fetchone()["id"]
    requirement = add_requirement(conn, ids, "unverified")
    change(client, headers(other, "administrator"), requirement, "missing")
    assert log_rows(conn, requirement)[0]["admin_id"] == other
