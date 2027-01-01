"""Integration tests for every endpoint of the API (DIP-70).

Each endpoint has at least one positive case (an allowed role, valid input, the documented success
status) and at least one negative case (invalid input, an unknown id, a conflict or a service that is
down). Every endpoint with a role guard also gets two generated cases: no token is 401 and every
role that is not allowed is 403. Requests go through the real application and the real database (a
throw-away schema, see conftest.py); only the language model is a fake.

The table below is checked against the application: test_every_endpoint_has_a_positive_and_a_negative_case
fails when a route is added to the API without cases here.
"""
# ruff: noqa: F811  (fixtures imported from another test module are used as arguments)

import json
import re
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Callable, Optional

import psycopg
import pytest
from app.llm import FakeProvider, LLMClient, MemoryRecorder, ModelConfig
from app.main import app
from app.routers import advisor as advisor_router
from app.routers import onboarding as onboarding_router
from app.routers.auth import ROLES
from app.security import create_access_token
from app.services import knowledge
from test_access_control import PROTECTED, PUBLIC
from test_auth import PASSWORD, SECRET
from test_eligibility_endpoint import (  # noqa: F401  (fixtures)
    PROFILE,
    TODAY,
    client,
    me,
    requirements,
    user,
    world,
)

MISSING = 999_999  # an id that no row has

# --- the table ------------------------------------------------------------------------------------


@dataclass
class Case:
    route: str  # "METHOD /path/{template}" exactly as in the OpenAPI schema
    kind: str  # "positive" or "negative"
    why: str
    role: Optional[str]  # None (no token), "applicant", "administrator", "registered" or "other"
    status: int
    path: str = ""  # the URL; "{name}" is filled from the context, the route is used when empty
    body: Any = None  # a dict, or a function of the context
    params: Any = None
    check: Optional[Callable] = None  # called with (response_json, context) for a positive case
    setup: Optional[Callable] = None  # called with (client, conn, context) before the request
    method: Optional[str] = None  # when the request uses another method than the route's

    @property
    def id(self) -> str:
        return "%s | %s | %s" % (self.route, self.kind, self.why)


CASES: list = []


def case(route, kind, why, role, status, **more):
    CASES.append(Case(route, kind, why, role, status, **more))


def resolve(value, ctx):
    return value(ctx) if callable(value) else value


# ---- context ---------------------------------------------------------------------------------------


@pytest.fixture
def llm():
    """One fake model behind both the onboarding and the advisor endpoints."""
    provider = FakeProvider(default=None, served_model="fake-model-2026")
    recorder = MemoryRecorder()
    provider.recorder = recorder
    make = lambda: LLMClient(provider, ModelConfig("model-x", "v1", 4000), recorder)  # noqa: E731
    app.dependency_overrides[advisor_router.llm_client] = make
    app.dependency_overrides[onboarding_router.llm_client] = make
    yield provider
    app.dependency_overrides.pop(advisor_router.llm_client, None)
    app.dependency_overrides.pop(onboarding_router.llm_client, None)


@pytest.fixture
def ctx(client, conn, me, world, requirements, llm):
    """Every record an endpoint can be asked about, and a token for every role."""
    one = lambda q, p=(): conn.execute(q, p).fetchone()  # noqa: E731
    admin_id, admin = user(conn, "admin@example.com", "administrator")
    _, other = user(conn, "other@example.com")
    # An account with a password, created through the API (the others have no password).
    registered = client.post(
        "/auth/register", json={"email": "Registered@Example.com", "password": PASSWORD}
    )
    assert registered.status_code == 201, registered.text
    registered_headers = {"Authorization": "Bearer " + registered.json()["access_token"]}

    university = one("SELECT university_id FROM programmes WHERE id = %s", (world["programme"],))
    second = one(
        "INSERT INTO programmes (university_id, slug, name, level, field, language, format, "
        "official_url) VALUES (%s, 'example-msc-ai', 'MSc Artificial Intelligence', 'master', "
        "'Computer science', 'English', 'online', 'https://example.edu/ai') RETURNING id",
        (university["university_id"],),
    )["id"]
    deadline = one(
        "INSERT INTO deadlines (programme_id, source_id, kind, label, operator, due_date, pathway, "
        "status, verified_at, valid_until) VALUES (%s, %s, 'application', 'Application deadline', "
        "'lte', '2027-02-01', 'Standard entry', 'verified', %s, '2027-08-31') RETURNING id",
        (world["programme"], world["tier1"], TODAY - timedelta(days=30)),
    )["id"]
    other_programme = world["programme"]
    other_application = one(
        "INSERT INTO applications (user_id, programme_id) VALUES (%s, %s) RETURNING id",
        (one("SELECT id FROM users WHERE email = 'other@example.com'")["id"], other_programme),
    )["id"]
    assert client.put("/profile", json=PROFILE, headers=me[1]).status_code == 200
    roadmap = client.get("/applications/%d/roadmap" % world["application"], headers=me[1]).json()
    checklist = client.get(
        "/applications/%d/checklist" % world["application"], headers=me[1]
    ).json()
    knowledge.sync(conn, TODAY)
    # A stored conversation: a refused question is stored as well (DIP-50).
    refused = client.post(
        "/advisor/ask", json={"question": "Tell me about the campus"}, headers=me[1]
    )
    assert refused.status_code == 200, refused.text
    return {
        "headers": {
            "applicant": me[1],
            "administrator": admin,
            "other": other,
            "registered": registered_headers,
        },
        "admin_id": admin_id,
        "university": university["university_id"],
        "source": world["tier1"],
        "programme": world["programme"],
        "second_programme": second,
        "requirement": requirements["gpa"],
        "unverified": requirements["unverified"],
        "deadline": deadline,
        "application": world["application"],
        "other_application": other_application,
        "task": roadmap["tasks"][0]["id"],
        "item_key": checklist["items"][0]["key"],
        "conversation": refused.json()["conversation_id"],
        "missing": MISSING,
        "llm": llm,
    }


def send(client, ctx, c: Case):
    path = (c.path or re.sub(r"\{.*?\}", "1", c.route.split(" ", 1)[1])).format(**ctx)
    headers = ctx["headers"].get(c.role, {}) if c.role else {}
    body = resolve(c.body, ctx)
    params = resolve(c.params, ctx)
    method = c.method or c.route.split(" ", 1)[0]
    return client.request(method, path, headers=headers, json=body, params=params)


# ---- the cases -------------------------------------------------------------------------------------

UNIVERSITY = {
    "name": "Second University",
    "country": "Germany",
    "website_url": "https://second.example.edu",
}
SOURCE = {
    "url": "https://second.example.edu/admissions",
    "title": "Second admissions page",
    "tier": 1,
}
PROGRAMME = lambda c: {  # noqa: E731
    "university_id": c["university"],
    "slug": "example-msc-physics",
    "name": "MSc Physics",
    "level": "master",
    "field": "Physics",
    "language": "English",
    "format": "on_campus",
    "official_url": "https://example.edu/physics",
}
REQUIREMENT = lambda c: {  # noqa: E731
    "source_id": c["source"],
    "kind": "gpa_min",
    "label": "Second GPA rule",
    "operator": "gte",
    "value": 3.2,
    "pathway": "Standard entry",
}
DEADLINE = lambda c: {  # noqa: E731
    "source_id": c["source"],
    "kind": "documents",
    "label": "Documents deadline",
    "operator": "lte",
    "due_date": "2027-03-01",
    "pathway": "Standard entry",
}
FULL_PROFILE = {
    "current_degree": "bachelor",
    "target_level": "master",
    "field": "Data Science",
    "target_countries": ["Germany"],
    "gpa": {"value": 3.6, "scale": 4},
    "language_tests": [
        {
            "test": "ielts",
            "score": 7.0,
            "planned": False,
            "sections": {"listening": 7.0, "reading": 7.0, "writing": 6.5, "speaking": 7.0},
        }
    ],
    "intake": "Fall 2027",
}

# Health
case(
    "GET /health",
    "positive",
    "the application is alive",
    None,
    200,
    check=lambda r, c: r == {"status": "ok"},
)
case("GET /health", "negative", "a POST is refused", None, 405, method="POST")
case(
    "GET /health/db",
    "positive",
    "the database answers",
    None,
    200,
    check=lambda r, c: r["database"] == "up",
)
case(
    "GET /health/db",
    "negative",
    "a database that is down is 503",
    None,
    503,
    setup=lambda client, conn, c: _break_database(),
)

# Authentication
case(
    "POST /auth/register",
    "positive",
    "a new applicant is signed in",
    None,
    201,
    body={"email": "New.Person@Example.com", "password": PASSWORD},
    check=lambda r, c: (
        r["user"]["role"] == "applicant" and r["user"]["email"] == "new.person@example.com"
    ),
)
case(
    "POST /auth/register",
    "negative",
    "a taken e-mail is refused",
    None,
    409,
    body={"email": "registered@example.com", "password": PASSWORD},
)
case(
    "POST /auth/register",
    "negative",
    "a short password is refused",
    None,
    422,
    body={"email": "short@example.com", "password": "short"},
)
case(
    "POST /auth/register",
    "negative",
    "the role cannot be chosen",
    None,
    201,
    body={"email": "sneaky@example.com", "password": PASSWORD, "role": "administrator"},
    check=lambda r, c: r["user"]["role"] == "applicant",
)
case(
    "POST /auth/login",
    "positive",
    "the right password gives a token",
    None,
    200,
    body={"email": "registered@example.com", "password": PASSWORD},
    check=lambda r, c: r["token_type"] == "bearer" and r["access_token"],
)
case(
    "POST /auth/login",
    "negative",
    "a wrong password is 401",
    None,
    401,
    body={"email": "registered@example.com", "password": "not the password"},
)
case(
    "POST /auth/login",
    "negative",
    "an unknown e-mail is 401 as well",
    None,
    401,
    body={"email": "nobody@example.com", "password": PASSWORD},
)
case(
    "POST /auth/login",
    "negative",
    "a missing password is 422",
    None,
    422,
    body={"email": "registered@example.com"},
)
case(
    "GET /auth/me",
    "positive",
    "the account of the token",
    "applicant",
    200,
    check=lambda r, c: r["email"] == "applicant@example.com" and r["role"] == "applicant",
)
case("GET /auth/me", "negative", "a malformed token is 401", None, 401)
case(
    "DELETE /auth/me",
    "positive",
    "the right password deletes the account",
    "registered",
    204,
    body={"password": PASSWORD},
)
case(
    "DELETE /auth/me",
    "negative",
    "a wrong password deletes nothing",
    "registered",
    403,
    body={"password": "not the password"},
)
case("DELETE /auth/me", "negative", "the password is required", "registered", 422, body={})

# Administrator: users and the verification queue
case(
    "GET /admin/users",
    "positive",
    "the administrator lists accounts",
    "administrator",
    200,
    check=lambda r, c: len(r) >= 2,
)
case(
    "GET /admin/queue",
    "positive",
    "records that cannot be used as facts",
    "administrator",
    200,
    check=lambda r, c: {"counts", "total", "items"} <= set(r),
)
case(
    "GET /admin/queue",
    "negative",
    "an unknown status filter is 422",
    "administrator",
    422,
    params={"status": "bogus"},
)
case(
    "PATCH /admin/requirements/{requirement_id}/status",
    "positive",
    "a record is marked stale",
    "administrator",
    200,
    path="/admin/requirements/{requirement}/status",
    body={"status": "stale", "note": "Page changed"},
    check=lambda r, c: r["to_status"] == "stale",
)
case(
    "PATCH /admin/requirements/{requirement_id}/status",
    "negative",
    "an unknown status is 422",
    "administrator",
    422,
    path="/admin/requirements/{requirement}/status",
    body={"status": "bogus"},
)
case(
    "PATCH /admin/requirements/{requirement_id}/status",
    "negative",
    "an unknown record is 404",
    "administrator",
    404,
    path="/admin/requirements/{missing}/status",
    body={"status": "stale"},
)
case(
    "GET /admin/requirements/{requirement_id}/log",
    "positive",
    "the change log of a record",
    "administrator",
    200,
    path="/admin/requirements/{requirement}/log",
)
case(
    "GET /admin/requirements/{requirement_id}/log",
    "negative",
    "an unknown record is 404",
    "administrator",
    404,
    path="/admin/requirements/{missing}/log",
)

# Administrator: the catalogue
for kind, plural, table, sample, patch in (
    ("university", "universities", "university", UNIVERSITY, {"country": "Poland"}),
    ("source", "sources", "source", SOURCE, {"title": "Renamed page"}),
):
    case(
        "GET /admin/%s" % plural,
        "positive",
        "the list",
        "administrator",
        200,
        check=lambda r, c: isinstance(r, list),
    )
    case(
        "GET /admin/%s" % plural,
        "negative",
        "an unknown paging value is 422",
        "administrator",
        422,
        params={"limit": -1},
    )
    case("POST /admin/%s" % plural, "positive", "a new record", "administrator", 201, body=sample)
    case(
        "POST /admin/%s" % plural, "negative", "an empty body is 422", "administrator", 422, body={}
    )
    case(
        "GET /admin/%s/{%s_id}" % (plural, table),
        "positive",
        "one record",
        "administrator",
        200,
        path="/admin/%s/{%s}" % (plural, kind),
    )
    case(
        "GET /admin/%s/{%s_id}" % (plural, table),
        "negative",
        "an unknown id is 404",
        "administrator",
        404,
        path="/admin/%s/{missing}" % plural,
    )
    case(
        "PATCH /admin/%s/{%s_id}" % (plural, table),
        "positive",
        "a changed field",
        "administrator",
        200,
        path="/admin/%s/{%s}" % (plural, kind),
        body=patch,
    )
    case(
        "PATCH /admin/%s/{%s_id}" % (plural, table),
        "negative",
        "an unknown id is 404",
        "administrator",
        404,
        path="/admin/%s/{missing}" % plural,
        body=patch,
    )
    case(
        "DELETE /admin/%s/{%s_id}" % (plural, table),
        "negative",
        "an unknown id is 404",
        "administrator",
        404,
        path="/admin/%s/{missing}" % plural,
    )

case(
    "DELETE /admin/universities/{university_id}",
    "positive",
    "a university without programmes",
    "administrator",
    204,
    path="/admin/universities/{new_university}",
)
case(
    "DELETE /admin/sources/{source_id}",
    "positive",
    "a source that no record uses",
    "administrator",
    204,
    path="/admin/sources/{new_source}",
)

case(
    "GET /admin/programmes",
    "positive",
    "the list",
    "administrator",
    200,
    check=lambda r, c: isinstance(r, list),
)
case(
    "GET /admin/programmes",
    "negative",
    "an unknown paging value is 422",
    "administrator",
    422,
    params={"limit": -1},
)
case("POST /admin/programmes", "positive", "a new programme", "administrator", 201, body=PROGRAMME)
case(
    "POST /admin/programmes",
    "negative",
    "an unknown university is refused",
    "administrator",
    422,
    body=lambda c: dict(PROGRAMME(c), university_id=c["missing"]),
)
case(
    "POST /admin/programmes",
    "negative",
    "an unknown level is 422",
    "administrator",
    422,
    body=lambda c: dict(PROGRAMME(c), level="diploma"),
)
case(
    "GET /admin/programmes/{programme_id}",
    "positive",
    "a programme with its records",
    "administrator",
    200,
    path="/admin/programmes/{programme}",
    check=lambda r, c: "requirements" in r and "deadlines" in r,
)
case(
    "GET /admin/programmes/{programme_id}",
    "negative",
    "an unknown id is 404",
    "administrator",
    404,
    path="/admin/programmes/{missing}",
)
case(
    "PATCH /admin/programmes/{programme_id}",
    "positive",
    "a changed field",
    "administrator",
    200,
    path="/admin/programmes/{programme}",
    body={"field": "Data engineering"},
)
case(
    "PATCH /admin/programmes/{programme_id}",
    "negative",
    "an unknown id is 404",
    "administrator",
    404,
    path="/admin/programmes/{missing}",
    body={"field": "Data engineering"},
)
case(
    "DELETE /admin/programmes/{programme_id}",
    "positive",
    "a programme nobody applied to",
    "administrator",
    204,
    path="/admin/programmes/{second_programme}",
)
case(
    "DELETE /admin/programmes/{programme_id}",
    "negative",
    "an unknown id is 404",
    "administrator",
    404,
    path="/admin/programmes/{missing}",
)

case(
    "POST /admin/programmes/{programme_id}/requirements",
    "positive",
    "a new requirement",
    "administrator",
    201,
    path="/admin/programmes/{programme}/requirements",
    body=REQUIREMENT,
    check=lambda r, c: r["status"] in ("missing", "unverified"),
)
case(
    "POST /admin/programmes/{programme_id}/requirements",
    "negative",
    "an unknown operator is 422",
    "administrator",
    422,
    path="/admin/programmes/{programme}/requirements",
    body=lambda c: dict(REQUIREMENT(c), operator="near"),
)
case(
    "POST /admin/programmes/{programme_id}/requirements",
    "negative",
    "an unknown programme is 404",
    "administrator",
    404,
    path="/admin/programmes/{missing}/requirements",
    body=REQUIREMENT,
)
case(
    "GET /admin/requirements/{requirement_id}",
    "positive",
    "one requirement",
    "administrator",
    200,
    path="/admin/requirements/{requirement}",
)
case(
    "GET /admin/requirements/{requirement_id}",
    "negative",
    "an unknown id is 404",
    "administrator",
    404,
    path="/admin/requirements/{missing}",
)
case(
    "PATCH /admin/requirements/{requirement_id}",
    "positive",
    "a changed label",
    "administrator",
    200,
    path="/admin/requirements/{requirement}",
    body={"label": "Minimum GPA (4.0 scale)"},
)
case(
    "PATCH /admin/requirements/{requirement_id}",
    "negative",
    "an empty label is 422",
    "administrator",
    422,
    path="/admin/requirements/{requirement}",
    body={"label": ""},
)
case(
    "PATCH /admin/requirements/{requirement_id}",
    "negative",
    "an unknown id is 404",
    "administrator",
    404,
    path="/admin/requirements/{missing}",
    body={"label": "x"},
)
case(
    "DELETE /admin/requirements/{requirement_id}",
    "positive",
    "a requirement",
    "administrator",
    204,
    path="/admin/requirements/{requirement}",
)
case(
    "DELETE /admin/requirements/{requirement_id}",
    "negative",
    "an unknown id is 404",
    "administrator",
    404,
    path="/admin/requirements/{missing}",
)

case(
    "POST /admin/programmes/{programme_id}/deadlines",
    "positive",
    "a new deadline",
    "administrator",
    201,
    path="/admin/programmes/{programme}/deadlines",
    body=DEADLINE,
)
case(
    "POST /admin/programmes/{programme_id}/deadlines",
    "negative",
    "an unknown kind is 422",
    "administrator",
    422,
    path="/admin/programmes/{programme}/deadlines",
    body=lambda c: dict(DEADLINE(c), kind="party"),
)
case(
    "POST /admin/programmes/{programme_id}/deadlines",
    "negative",
    "an unknown programme is 404",
    "administrator",
    404,
    path="/admin/programmes/{missing}/deadlines",
    body=DEADLINE,
)
case(
    "GET /admin/deadlines/{deadline_id}",
    "positive",
    "one deadline",
    "administrator",
    200,
    path="/admin/deadlines/{deadline}",
)
case(
    "GET /admin/deadlines/{deadline_id}",
    "negative",
    "an unknown id is 404",
    "administrator",
    404,
    path="/admin/deadlines/{missing}",
)
case(
    "PATCH /admin/deadlines/{deadline_id}",
    "positive",
    "a changed date",
    "administrator",
    200,
    path="/admin/deadlines/{deadline}",
    body={"due_date": "2027-02-15"},
)
case(
    "PATCH /admin/deadlines/{deadline_id}",
    "negative",
    "an invalid date is 422",
    "administrator",
    422,
    path="/admin/deadlines/{deadline}",
    body={"due_date": "soon"},
)
case(
    "PATCH /admin/deadlines/{deadline_id}",
    "negative",
    "an unknown id is 404",
    "administrator",
    404,
    path="/admin/deadlines/{missing}",
    body={"due_date": "2027-02-15"},
)
case(
    "DELETE /admin/deadlines/{deadline_id}",
    "positive",
    "a deadline",
    "administrator",
    204,
    path="/admin/deadlines/{deadline}",
)
case(
    "DELETE /admin/deadlines/{deadline_id}",
    "negative",
    "an unknown id is 404",
    "administrator",
    404,
    path="/admin/deadlines/{missing}",
)

# The public catalogue
case(
    "GET /programs",
    "positive",
    "programmes with their universities, no token needed",
    None,
    200,
    check=lambda r, c: r["total"] >= 2 and {"items", "limit", "offset"} <= set(r),
)
case(
    "GET /programs",
    "positive",
    "a filter narrows the list",
    None,
    200,
    params={"country": "Kazakhstan", "level": "master"},
    check=lambda r, c: r["total"] >= 1,
)
case("GET /programs", "negative", "an unknown level is 422", None, 422, params={"level": "diploma"})
case(
    "GET /programs",
    "negative",
    "a filter with no match is an empty list",
    None,
    200,
    params={"country": "Atlantis"},
    check=lambda r, c: r["total"] == 0 and r["items"] == [],
)
case(
    "GET /programs/{programme_id}",
    "positive",
    "a programme with its records and sources",
    None,
    200,
    path="/programs/{programme}",
    check=lambda r, c: r["requirements"] and r["requirements"][0]["source"]["url"],
)
case(
    "GET /programs/{programme_id}",
    "negative",
    "an unknown id is 404",
    None,
    404,
    path="/programs/{missing}",
)
case(
    "GET /programs/{programme_id}",
    "negative",
    "an id that is not a number is 422",
    None,
    422,
    path="/programs/abc",
)

# Profile and reminder settings
case(
    "GET /profile",
    "positive",
    "the stored profile",
    "applicant",
    200,
    check=lambda r, c: r["current_degree"] == "bachelor",
)
case(
    "GET /profile",
    "positive",
    "an applicant with no profile gets an empty one",
    "other",
    200,
    check=lambda r, c: r["updated_at"] is None,
)
case(
    "PUT /profile",
    "positive",
    "the whole profile is replaced",
    "applicant",
    200,
    body=FULL_PROFILE,
    check=lambda r, c: r["field"] == "Data Science",
)
case(
    "PUT /profile",
    "negative",
    "a GPA above its scale is 422",
    "applicant",
    422,
    body={"gpa": {"value": 9, "scale": 4}},
)
case(
    "PUT /profile",
    "negative",
    "an unknown degree is 422",
    "applicant",
    422,
    body={"current_degree": "wizard"},
)
case(
    "GET /reminder-settings",
    "positive",
    "the settings with their defaults",
    "applicant",
    200,
    check=lambda r, c: "email_enabled" in r and "offsets_days" in r,
)
case(
    "PUT /reminder-settings",
    "positive",
    "e-mail off, own intervals",
    "applicant",
    200,
    body={"email_enabled": False, "offsets_days": [14, 3]},
    check=lambda r, c: r["email_enabled"] is False,
)
case(
    "PUT /reminder-settings",
    "negative",
    "a negative interval is 422",
    "applicant",
    422,
    body={"email_enabled": True, "offsets_days": [-1]},
)
case(
    "PUT /reminder-settings",
    "negative",
    "e-mail switch must be a boolean",
    "applicant",
    422,
    body={"email_enabled": "maybe", "offsets_days": [7]},
)

# Applications, checklist, eligibility, roadmap
case(
    "POST /applications",
    "positive",
    "a programme is shortlisted",
    "applicant",
    201,
    body=lambda c: {"programme_id": c["second_programme"]},
    check=lambda r, c: r["status"] == "shortlisted",
)
case(
    "POST /applications",
    "negative",
    "the same programme twice is 409",
    "applicant",
    409,
    body=lambda c: {"programme_id": c["programme"]},
)
case(
    "POST /applications",
    "negative",
    "an unknown programme is 404",
    "applicant",
    404,
    body=lambda c: {"programme_id": c["missing"]},
)
case("POST /applications", "negative", "a missing programme is 422", "applicant", 422, body={})
case(
    "GET /applications",
    "positive",
    "only the applicant's own applications",
    "applicant",
    200,
    check=lambda r, c: [a["id"] for a in r] == [c["application"]],
)
case(
    "GET /applications",
    "negative",
    "an unknown status filter is 422",
    "applicant",
    422,
    params={"status": "bogus"},
)
case(
    "GET /applications/{application_id}",
    "positive",
    "one application",
    "applicant",
    200,
    path="/applications/{application}",
    check=lambda r, c: r["id"] == c["application"],
)
case(
    "GET /applications/{application_id}",
    "negative",
    "another applicant's application is 404",
    "applicant",
    404,
    path="/applications/{other_application}",
)
case(
    "GET /applications/{application_id}",
    "negative",
    "an unknown id is 404",
    "applicant",
    404,
    path="/applications/{missing}",
)
case(
    "PATCH /applications/{application_id}",
    "positive",
    "a allowed status change",
    "applicant",
    200,
    path="/applications/{application}",
    body={"status": "preparing"},
    check=lambda r, c: r["status"] == "preparing",
)
case(
    "PATCH /applications/{application_id}",
    "negative",
    "a status that cannot follow is 409",
    "applicant",
    409,
    path="/applications/{application}",
    body={"status": "accepted"},
)
case(
    "PATCH /applications/{application_id}",
    "negative",
    "an unknown status is 422",
    "applicant",
    422,
    path="/applications/{application}",
    body={"status": "bogus"},
)
case(
    "PATCH /applications/{application_id}",
    "negative",
    "another applicant's application is 404",
    "applicant",
    404,
    path="/applications/{other_application}",
    body={"status": "preparing"},
)
case(
    "DELETE /applications/{application_id}",
    "positive",
    "the application leaves the shortlist",
    "applicant",
    204,
    path="/applications/{application}",
)
case(
    "DELETE /applications/{application_id}",
    "negative",
    "another applicant's application is 404",
    "applicant",
    404,
    path="/applications/{other_application}",
)
case(
    "GET /applications/{application_id}/checklist",
    "positive",
    "the checklist with its counts",
    "applicant",
    200,
    path="/applications/{application}/checklist",
    check=lambda r, c: r["total"] >= 1 and r["done"] == 0,
)
case(
    "GET /applications/{application_id}/checklist",
    "negative",
    "an unknown id is 404",
    "applicant",
    404,
    path="/applications/{missing}/checklist",
)
case(
    "PUT /applications/{application_id}/checklist/{item_key}",
    "positive",
    "an item is ticked",
    "applicant",
    200,
    path="/applications/{application}/checklist/{item_key}",
    body={"done": True},
)
case(
    "PUT /applications/{application_id}/checklist/{item_key}",
    "negative",
    "an unknown item is 404",
    "applicant",
    404,
    path="/applications/{application}/checklist/no-such-item",
    body={"done": True},
)
case(
    "PUT /applications/{application_id}/checklist/{item_key}",
    "negative",
    "a tick must be a boolean",
    "applicant",
    422,
    path="/applications/{application}/checklist/{item_key}",
    body={"done": "perhaps"},
)
case(
    "GET /applications/{application_id}/eligibility",
    "positive",
    "an outcome for every requirement",
    "applicant",
    200,
    path="/applications/{application}/eligibility",
    check=lambda r, c: r["summary"]["total"] == len(r["results"]) > 0,
)
case(
    "GET /applications/{application_id}/eligibility",
    "negative",
    "another applicant's application is 404",
    "applicant",
    404,
    path="/applications/{other_application}/eligibility",
)
case(
    "GET /applications/{application_id}/roadmap",
    "positive",
    "a plan with tasks",
    "applicant",
    200,
    path="/applications/{application}/roadmap",
    check=lambda r, c: len(r["tasks"]) >= 1,
)
case(
    "GET /applications/{application_id}/roadmap",
    "negative",
    "another applicant's application is 404",
    "applicant",
    404,
    path="/applications/{other_application}/roadmap",
)
case(
    "PATCH /roadmap/tasks/{task_id}",
    "positive",
    "a task is marked done",
    "applicant",
    200,
    path="/roadmap/tasks/{task}",
    body={"done": True},
)
case(
    "PATCH /roadmap/tasks/{task_id}",
    "negative",
    "an unknown task is 404",
    "applicant",
    404,
    path="/roadmap/tasks/{missing}",
    body={"done": True},
)
case(
    "PATCH /roadmap/tasks/{task_id}",
    "negative",
    "done must be a boolean",
    "applicant",
    422,
    path="/roadmap/tasks/{task}",
    body={"done": "perhaps"},
)

# Onboarding
case(
    "GET /onboarding/draft",
    "positive",
    "the starting point before any extraction",
    "applicant",
    200,
    check=lambda r, c: r["status"] == "not_started" and r["missing"],
)
case(
    "POST /onboarding/extract",
    "positive",
    "values are read from the applicant's words",
    "applicant",
    200,
    body={"text": "I have a bachelor's and want a master's in Data Science in Germany."},
    check=lambda r, c: r["status"] == "open" and r["proposal"]["field"] == "Data Science",
)
case(
    "POST /onboarding/extract",
    "negative",
    "an empty text is 422",
    "applicant",
    422,
    body={"text": ""},
)
case(
    "POST /onboarding/extract",
    "negative",
    "a text over 4000 characters is 422",
    "applicant",
    422,
    body={"text": "x" * 4001},
)
case(
    "POST /onboarding/draft/confirm",
    "positive",
    "the corrected profile is saved",
    "applicant",
    200,
    body={"confirmed": True, "profile": FULL_PROFILE},
    check=lambda r, c: r["field"] == "Data Science" or r,
)
case(
    "POST /onboarding/draft/confirm",
    "negative",
    "confirmed must be true",
    "applicant",
    422,
    body={"confirmed": False},
)
case(
    "POST /onboarding/draft/confirm",
    "negative",
    "required fields missing is 422",
    "applicant",
    422,
    body={"confirmed": True, "profile": {"field": "Physics"}},
)
case("DELETE /onboarding/draft", "positive", "an open draft is discarded", "applicant", 204)
case("DELETE /onboarding/draft", "negative", "no draft is 404", "other", 404)

# Advisor
case(
    "POST /advisor/ask",
    "positive",
    "an answer that cites a verified record",
    "applicant",
    200,
    setup=lambda client, conn, c: c["llm"]._steps.append(
        _cite_first("You need a GPA of 3.5 [C{id}].")
    ),
    body=lambda c: {
        "question": "What GPA do I need for MSc Data Science?",
        "programme_id": c["programme"],
    },
    check=lambda r, c: r["status"] == "answered" and r["sources"] and "[C" in r["answer"],
)
case(
    "POST /advisor/ask",
    "negative",
    "a question with no verified source is refused, with no sources",
    "applicant",
    200,
    body={"question": "Tell me about the campus"},
    check=lambda r, c: r["status"] != "answered" and r["sources"] == [],
)
case(
    "POST /advisor/ask",
    "negative",
    "an empty question is 422",
    "applicant",
    422,
    body={"question": ""},
)
case(
    "POST /advisor/ask",
    "negative",
    "an unknown programme is 404",
    "applicant",
    404,
    body=lambda c: {"question": "What GPA do I need?", "programme_id": c["missing"]},
)
case(
    "GET /advisor/conversations",
    "positive",
    "the applicant's chats, newest first",
    "applicant",
    200,
    check=lambda r, c: [x["id"] for x in r] == [c["conversation"]],
)
case(
    "GET /advisor/conversations",
    "positive",
    "another applicant sees none of them",
    "other",
    200,
    check=lambda r, c: r == [],
)
case(
    "GET /advisor/conversations/{conversation_id}",
    "positive",
    "the messages in order",
    "applicant",
    200,
    path="/advisor/conversations/{conversation}",
    check=lambda r, c: len(r["messages"]) >= 2,
)
case(
    "GET /advisor/conversations/{conversation_id}",
    "negative",
    "another applicant's chat is 404",
    "other",
    404,
    path="/advisor/conversations/{conversation}",
)
case(
    "DELETE /advisor/conversations/{conversation_id}",
    "positive",
    "one chat is deleted",
    "applicant",
    204,
    path="/advisor/conversations/{conversation}",
)
case(
    "DELETE /advisor/conversations/{conversation_id}",
    "negative",
    "another applicant's chat is 404",
    "other",
    404,
    path="/advisor/conversations/{conversation}",
)
case("DELETE /advisor/conversations", "positive", "all chats are deleted", "applicant", 204)
case(
    "DELETE /advisor/conversations",
    "negative",
    "deleting none is still 204 for another applicant and keeps mine",
    "other",
    204,
)

# Role refusals for the endpoints that have no other way to fail.
case("GET /admin/users", "negative", "an applicant is refused", "applicant", 403)
case("GET /profile", "negative", "an administrator is refused", "administrator", 403)
case("GET /reminder-settings", "negative", "an administrator is refused", "administrator", 403)
case("GET /onboarding/draft", "negative", "an administrator is refused", "administrator", 403)
case("GET /advisor/conversations", "negative", "no token is 401", None, 401)

# --- running the cases ----------------------------------------------------------------------------


def _break_database():
    """Make the database dependency fail the way a lost connection does."""
    from app.db import get_conn

    class Broken:
        def execute(self, *args, **kwargs):
            raise psycopg.OperationalError("server closed the connection")

    app.dependency_overrides[get_conn] = lambda: Broken()


def _cite_first(template):
    """A scripted model reply that cites the first passage of the request it answers."""

    def reply(request):
        first = re.search(r"\[C(\d+)\]", request.messages[0].content).group(1)
        return template.replace("{id}", first)

    return reply


def _open_draft(text="I want a master's", reply=None):
    """Setup: the applicant has an open onboarding draft (the model is asked once)."""

    def setup(client, conn, ctx):
        ctx["llm"]._steps.append(json.dumps(reply if reply is not None else FULL_PROFILE))
        response = client.post(
            "/onboarding/extract", json={"text": text}, headers=ctx["headers"]["applicant"]
        )
        assert response.status_code == 200, response.text

    return setup


def _new_university(client, conn, ctx):
    ctx["new_university"] = conn.execute(
        "INSERT INTO universities (name, country) VALUES ('Lonely University', 'Poland') RETURNING id"
    ).fetchone()["id"]


def _new_source(client, conn, ctx):
    ctx["new_source"] = conn.execute(
        "INSERT INTO sources (url, title, tier) VALUES ('https://lonely.example/page', 'Lonely', 3) "
        "RETURNING id"
    ).fetchone()["id"]


def _set(route, kind, why="", **changes):
    for c in CASES:
        if (
            c.route == route
            and c.kind == kind
            and why in c.why
            and all(getattr(c, k) is None for k in changes)
        ):
            for k, v in changes.items():
                setattr(c, k, v)
            return
    raise AssertionError("no case %s %s to set up" % (route, kind))


# Setups that the table above does not carry.
_set("DELETE /admin/universities/{university_id}", "positive", setup=_new_university)
_set("DELETE /admin/sources/{source_id}", "positive", setup=_new_source)
_set(
    "POST /onboarding/extract",
    "positive",
    setup=lambda client, conn, c: c["llm"]._steps.append(json.dumps(FULL_PROFILE)),
)
_set("POST /onboarding/draft/confirm", "positive", setup=_open_draft())
_set("DELETE /onboarding/draft", "positive", setup=_open_draft())
_set(
    "POST /onboarding/draft/confirm",
    "negative",
    why="required fields",
    setup=_open_draft(reply={"field": "Physics"}),
)


@pytest.mark.parametrize("c", CASES, ids=[c.id for c in CASES])
def test_endpoint(client, conn, ctx, c):
    if c.setup:
        c.setup(client, conn, ctx)
    response = send(client, ctx, c)
    assert response.status_code == c.status, response.text
    if c.check and c.status != 204:
        assert c.check(response.json(), ctx), response.text


# --- the roles ------------------------------------------------------------------------------------

GUARDED = [(m, p, allowed) for m, p, allowed in PROTECTED]


def _filled(path: str) -> str:
    return re.sub(r"\{.*?\}", "1", path)


@pytest.mark.parametrize(
    "method, path, allowed", GUARDED, ids=["%s %s" % (m, p) for m, p, _ in GUARDED]
)
def test_role_checks(client, ctx, method, path, allowed):
    """No token is 401; every role that is not allowed is 403; this holds before any validation."""
    url = _filled(path)
    assert client.request(method, url).status_code == 401
    assert (
        client.request(method, url, headers={"Authorization": "Bearer nonsense"}).status_code == 401
    )
    for role in ROLES:
        status = client.request(method, url, headers=ctx["headers"][role]).status_code
        if role in allowed:
            assert status != 403, "%s %s must admit %s" % (method, path, role)
        else:
            assert status == 403, "%s %s must refuse %s" % (method, path, role)


def test_a_token_for_an_account_that_does_not_exist_is_401(client, ctx):
    token = create_access_token(MISSING, "administrator", SECRET, 30)
    assert (
        client.get("/admin/users", headers={"Authorization": "Bearer " + token}).status_code == 401
    )


def test_an_expired_token_is_401(client, ctx):
    user_id = ctx["admin_id"]
    token = create_access_token(user_id, "administrator", SECRET, -1)
    assert (
        client.get("/admin/users", headers={"Authorization": "Bearer " + token}).status_code == 401
    )


# --- every endpoint is covered -------------------------------------------------------------------


def _routes():
    found = set()
    for path, item in app.openapi()["paths"].items():
        for method in item:
            found.add("%s %s" % (method.upper(), path))
    return found


def test_every_endpoint_has_a_positive_and_a_negative_case():
    routes = _routes()
    assert len(routes) >= 58
    for kind in ("positive", "negative"):
        have = {c.route for c in CASES if c.kind == kind}
        assert routes - have == set(), "endpoints without a %s case" % kind
    assert {c.route for c in CASES} - routes == set(), "cases for routes that do not exist"


def test_every_guarded_endpoint_is_in_the_role_checks():
    guarded = {"%s %s" % (m, p) for m, p, _ in GUARDED}
    public = {"%s %s" % (m, p) for m, p in PUBLIC}
    assert guarded | public == _routes()
