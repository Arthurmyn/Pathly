"""Role-based access control (DIP-28): every route is public or guarded; every guard is tested."""

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.config import get_settings
from app.db import get_conn
from app.main import app
from app.routers import (
    admin,
    advisor,
    applications,
    auth,
    catalogue,
    onboarding,
    profile,
    programmes,
    reminder_settings,
    roadmap,
)
from app.routers.auth import ROLES, require_roles
from app.security import create_access_token
from test_auth import PASSWORD, SECRET, make_settings, register

# Routes that need no account. Anything else must carry a role guard (see test_every_route_...).
PUBLIC = {
    ("GET", "/health"),
    ("GET", "/health/db"),
    ("POST", "/auth/register"),
    ("POST", "/auth/login"),
    # The public catalogue (DIP-35).
    ("GET", "/programs"),
    ("GET", "/programs/{programme_id}"),
}


# DIP-34: create, read, update and delete for the catalogue, all administrator-only.
CATALOGUE_ROUTES = {
    ("GET", "/admin/universities"),
    ("POST", "/admin/universities"),
    ("GET", "/admin/sources"),
    ("POST", "/admin/sources"),
    ("GET", "/admin/programmes"),
    ("POST", "/admin/programmes"),
    ("POST", "/admin/programmes/{programme_id}/requirements"),
    ("POST", "/admin/programmes/{programme_id}/deadlines"),
}
for _path, _id in (
    ("universities", "university"),
    ("sources", "source"),
    ("programmes", "programme"),
    ("requirements", "requirement"),
    ("deadlines", "deadline"),
):
    for _method in ("GET", "PATCH", "DELETE"):
        CATALOGUE_ROUTES.add((_method, "/admin/%s/{%s_id}" % (_path, _id)))


def _guards(dependant):
    """The allowed-role sets of every role guard in a route's dependency tree."""
    found = []
    for dep in dependant.dependencies:
        allowed = getattr(dep.call, "allowed_roles", None)
        if allowed is not None:
            found.append(allowed)
        found.extend(_guards(dep))
    return found


# Every router the app includes. FastAPI keeps included routers lazy, so the audit reads their own
# route lists; test_the_audit_sees_every_route_in_the_openapi_schema fails if a router is missing.
ROUTERS = [
    app.router,
    auth.router,
    admin.router,
    catalogue.router,
    programmes.router,
    profile.router,
    applications.router,
    roadmap.router,
    reminder_settings.router,
    onboarding.router,
    advisor.router,
]


def _routes():
    for router in ROUTERS:
        for route in router.routes:
            if isinstance(route, APIRoute):
                for method in sorted(route.methods):
                    yield method, route.path, _guards(route.dependant)


PROTECTED = [(m, p, g[0]) for m, p, g in _routes() if (m, p) not in PUBLIC and g]


def test_every_route_is_public_or_has_a_role_guard():
    unguarded = [(m, p) for m, p, g in _routes() if (m, p) not in PUBLIC and not g]
    assert unguarded == [], "add a role guard (or list the route in PUBLIC on purpose)"
    assert PROTECTED, "no protected routes found"


def test_the_audit_sees_every_route_in_the_openapi_schema():
    exposed = {
        (method.upper(), path) for path, item in app.openapi()["paths"].items() for method in item
    }
    audited = {(m, p) for m, p, _ in _routes()}
    assert exposed == audited, "register the new router in ROUTERS"


def test_public_routes_are_not_guarded():
    for method, path, guards in _routes():
        if (method, path) in PUBLIC:
            assert guards == [], "%s %s is public but guarded" % (method, path)


def test_the_routes_this_task_protects_are_covered():
    assert {(m, p) for m, p, _ in PROTECTED} == {
        ("GET", "/auth/me"),
        ("GET", "/admin/users"),
        ("GET", "/admin/queue"),
        ("PATCH", "/admin/requirements/{requirement_id}/status"),
        ("GET", "/admin/requirements/{requirement_id}/log"),
        # DIP-36: the applicant's own profile.
        ("GET", "/profile"),
        ("PUT", "/profile"),
        # DIP-65: the applicant's own reminder settings.
        ("GET", "/reminder-settings"),
        ("PUT", "/reminder-settings"),
        # DIP-39: the applicant's own application.
        ("GET", "/applications/{application_id}/eligibility"),
        # DIP-41: the roadmap of the applicant's own application and its tasks.
        ("GET", "/applications/{application_id}/roadmap"),
        ("PATCH", "/roadmap/tasks/{task_id}"),
        # DIP-42: the applicant's own applications (the shortlist), their status and checklist.
        ("POST", "/applications"),
        ("GET", "/applications"),
        ("GET", "/applications/{application_id}"),
        ("PATCH", "/applications/{application_id}"),
        ("DELETE", "/applications/{application_id}"),
        ("GET", "/applications/{application_id}/checklist"),
        ("PUT", "/applications/{application_id}/checklist/{item_key}"),
        # DIP-45: onboarding profile extraction and confirmation.
        ("GET", "/onboarding/draft"),
        ("POST", "/onboarding/extract"),
        ("POST", "/onboarding/draft/confirm"),
        ("DELETE", "/onboarding/draft"),
        # DIP-48: the advisor.
        ("POST", "/advisor/ask"),
        # DIP-50: the applicant's advisor chat history.
        ("GET", "/advisor/conversations"),
        ("GET", "/advisor/conversations/{conversation_id}"),
        ("DELETE", "/advisor/conversations/{conversation_id}"),
        ("DELETE", "/advisor/conversations"),
        # DIP-52: deleting the applicant's own account and data.
        ("DELETE", "/auth/me"),
    } | CATALOGUE_ROUTES


@pytest.fixture
def client(conn):
    conn.execute("SELECT 1")  # makes transaction blocks savepoints, so the rollback cleans up
    app.dependency_overrides[get_conn] = lambda: conn
    app.dependency_overrides[get_settings] = lambda: make_settings()
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def tokens(client, conn):
    """A valid token for one applicant and one administrator."""
    result = {"applicant": register(client, "applicant@example.com").json()["access_token"]}
    admin = conn.execute(
        "INSERT INTO users (email, role) VALUES ('admin@example.com', 'administrator') RETURNING id"
    ).fetchone()["id"]
    result["administrator"] = create_access_token(admin, "administrator", SECRET, 30)
    return result


def call(client, method, path, token=None):
    headers = {"Authorization": "Bearer " + token} if token else {}
    return client.request(method, path, headers=headers)


@pytest.mark.parametrize("method, path, allowed", PROTECTED)
def test_no_token_is_401_wrong_role_is_403_allowed_role_is_200(
    client, tokens, method, path, allowed
):
    assert call(client, method, path).status_code == 401
    assert call(client, method, path, "not-a-token").status_code == 401
    for role in ROLES:
        status = call(client, method, path, tokens[role]).status_code
        if "{" in path or method != "GET":
            # The path is called as written and without a body, so an allowed role gets past the
            # guard and is then refused for the invalid id or body; what matters here is 403 or
            # not 403. What these routes do is tested in test_admin_queue.py and
            # test_admin_catalogue.py.
            assert (status == 403) is (role not in allowed), "%s %s as %s" % (method, path, role)
        else:
            assert status == (200 if role in allowed else 403), "%s %s as %s" % (method, path, role)


def test_admin_users_lists_accounts_without_password_hashes(client, tokens):
    response = call(client, "GET", "/admin/users", tokens["administrator"])
    assert response.status_code == 200
    assert [u["email"] for u in response.json()] == ["applicant@example.com", "admin@example.com"]
    assert "password" not in response.text and "scrypt" not in response.text


def test_the_role_comes_from_the_database_not_from_the_token(client, conn, tokens):
    applicant_id = conn.execute("SELECT id FROM users WHERE role = 'applicant'").fetchone()["id"]
    claiming = create_access_token(applicant_id, "administrator", SECRET, 30)  # signed, but false
    assert call(client, "GET", "/admin/users", claiming).status_code == 403
    conn.execute("UPDATE users SET role = 'administrator' WHERE id = %s", (applicant_id,))
    assert call(client, "GET", "/admin/users", tokens["applicant"]).status_code == 200
    conn.execute("UPDATE users SET role = 'applicant' WHERE id = %s", (applicant_id,))
    assert call(client, "GET", "/admin/users", tokens["applicant"]).status_code == 403


def test_registering_cannot_create_an_administrator(client):
    response = client.post(
        "/auth/register",
        json={"email": "sneaky@example.com", "password": PASSWORD, "role": "administrator"},
    )
    token = response.json()["access_token"]
    assert call(client, "GET", "/admin/users", token).status_code == 403


@pytest.mark.parametrize("roles", [(), ("owner",), ("applicant", "owner")])
def test_a_guard_for_an_unknown_role_cannot_be_built(roles):
    with pytest.raises(ValueError):
        require_roles(*roles)
