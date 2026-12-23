"""DELETE /auth/me (DIP-52): an applicant deletes the account, profile, applications and chat
history, and no personal data remains. The language model is a fake."""
# ruff: noqa: F811  (fixtures imported from another test module are used as arguments)

import json
from datetime import date

import pytest

from app.jobs import reminders
from app.llm import FakeProvider, LLMClient, MemoryRecorder, ModelConfig
from app.main import app
from app.routers import advisor as advisor_router
from app.routers import onboarding as onboarding_router
from stub_email import StubEmailSender
from test_advisor import built, cite_first  # noqa: F401  (fixtures)
from test_auth import PASSWORD, register
from test_eligibility_endpoint import (  # noqa: F401  (fixtures)
    PROFILE,
    client,
    me,
    requirements,
    save_profile,
    user,
    world,
)
from test_onboarding_api import FIRST

EMAIL = "leaving@example.com"
MARKER = "Xylography"  # a word only the leaving applicant ever writes
REMINDER_DAY = date(2027, 1, 25)  # 7 days before the deadline `built` adds
OFFSETS = (7,)

# Tables an applicant's data lives in. The footprint test fills every one of them.
APPLICANT_TABLES = {
    "users",
    "applicant_profiles",
    "applications",
    "application_checklist_ticks",
    "eligibility_results",
    "roadmaps",
    "roadmap_tasks",
    "roadmap_task_dependencies",
    "reminders",
    "onboarding_drafts",
    "onboarding_extractions",
    "conversations",
    "messages",
}


@pytest.fixture
def model():
    """One fake language model behind both onboarding and the advisor."""
    provider = FakeProvider(default=None, served_model="fake-model-2026")
    client = LLMClient(provider, ModelConfig("model-x", "v1", 4000), MemoryRecorder())
    app.dependency_overrides[onboarding_router.llm_client] = lambda: client
    app.dependency_overrides[advisor_router.llm_client] = lambda: client
    yield provider
    app.dependency_overrides.pop(onboarding_router.llm_client, None)
    app.dependency_overrides.pop(advisor_router.llm_client, None)


def tables(conn):
    return [
        r["table_name"]
        for r in conn.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = current_schema() AND table_type = 'BASE TABLE' "
            "ORDER BY table_name"
        ).fetchall()
    ]


def snapshot(conn):
    """Every row of every table, as text, so two snapshots compare the whole database."""
    return {
        t: sorted(r["row"] for r in conn.execute("SELECT to_jsonb(t)::text AS row FROM %s t" % t))
        for t in tables(conn)
    }


def rows_mentioning(conn, text):
    """Tables with a row whose text contains `text` (any column, any case)."""
    found = {}
    for t in tables(conn):
        n = conn.execute(
            "SELECT count(*) AS n FROM %s t WHERE t::text ILIKE %%s" % t, ("%" + text + "%",)
        ).fetchone()["n"]
        if n:
            found[t] = n
    return found


def delete_me(client, headers, password=PASSWORD):
    return client.request("DELETE", "/auth/me", json={"password": password}, headers=headers)


def ok(response, code=200):
    assert response.status_code == code, response.text
    return response.json() if response.content else None


def everything(client, conn, model, headers, programme):
    """Use every feature that stores applicant data."""
    ok(client.put("/profile", json={**PROFILE, "field": MARKER + " studies"}, headers=headers))
    application = ok(
        client.post("/applications", json={"programme_id": programme}, headers=headers), 201
    )["id"]
    ok(client.get("/applications/%d/eligibility" % application, headers=headers))
    checklist = ok(client.get("/applications/%d/checklist" % application, headers=headers))
    key = checklist["items"][0]["key"]
    ok(
        client.put(
            "/applications/%d/checklist/%s" % (application, key),
            json={"done": True},
            headers=headers,
        )
    )
    roadmap = ok(client.get("/applications/%d/roadmap" % application, headers=headers))
    ok(
        client.patch(
            "/roadmap/tasks/%d" % roadmap["tasks"][0]["id"], json={"done": True}, headers=headers
        )
    )
    model._steps.append(json.dumps(FIRST))
    ok(
        client.post(
            "/onboarding/extract",
            json={"text": "I studied %s and want a master's." % MARKER},
            headers=headers,
        )
    )
    model._steps.append(cite_first("You need IELTS 6.5 overall [C{id}]."))
    question = "What IELTS score do I need for MSc Data Science? I studied %s." % MARKER
    first = ok(client.post("/advisor/ask", json={"question": question}, headers=headers))
    ok(
        client.post(
            "/advisor/ask",
            json={"question": "Tell me a joke", "conversation_id": first["conversation_id"]},
            headers=headers,
        )
    )
    return application


def send_reminders(conn):
    reminders.run(conn, REMINDER_DAY, StubEmailSender(), OFFSETS)


# --- the endpoint -------------------------------------------------------------------------------


def test_no_personal_data_remains_after_deletion(client, conn, me, world, built, model):
    """The leaving applicant uses every feature; another applicant has data too. After deletion
    the database is exactly what it was before the account existed: every row of every table."""
    # The other applicant's data, made before the snapshot, so it must survive untouched.
    save_profile(client, me[1], PROFILE)
    ok(client.get("/applications/%d/roadmap" % world["application"], headers=me[1]))
    model._steps.append(cite_first("You need IELTS 6.5 overall [C{id}]."))
    ok(client.post("/advisor/ask", json={"question": "What IELTS score?"}, headers=me[1]))
    send_reminders(conn)
    before = snapshot(conn)

    headers = {"Authorization": "Bearer " + ok(register(client, EMAIL), 201)["access_token"]}
    leaving = conn.execute("SELECT id FROM users WHERE email = %s", (EMAIL,)).fetchone()["id"]
    everything(client, conn, model, headers, world["programme"])
    send_reminders(conn)
    filled = snapshot(conn)
    grown = {t for t in filled if len(filled[t]) > len(before[t])}
    assert grown == APPLICANT_TABLES, "the footprint must reach every table with applicant data"
    assert set(rows_mentioning(conn, MARKER)) >= {"applicant_profiles", "messages"}
    assert "users" in rows_mentioning(conn, EMAIL)

    assert delete_me(client, headers).status_code == 204

    assert snapshot(conn) == before
    assert rows_mentioning(conn, EMAIL) == {}
    assert rows_mentioning(conn, MARKER) == {}
    assert conn.execute("SELECT 1 FROM users WHERE id = %s", (leaving,)).fetchone() is None


def test_the_token_stops_working_and_the_email_can_register_again(client, conn):
    first = ok(register(client, EMAIL), 201)
    headers = {"Authorization": "Bearer " + first["access_token"]}
    assert delete_me(client, headers).status_code == 204
    assert client.get("/auth/me", headers=headers).status_code == 401
    assert client.get("/profile", headers=headers).status_code == 401
    assert delete_me(client, headers).status_code == 401
    assert (
        client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD}).status_code == 401
    )
    again = ok(register(client, EMAIL), 201)
    assert again["user"]["id"] != first["user"]["id"]  # a new account, nothing carried over
    new = {"Authorization": "Bearer " + again["access_token"]}
    assert ok(client.get("/auth/me", headers=new))["id"] == again["user"]["id"]
    assert client.get("/auth/me", headers=headers).status_code == 401  # the old token stays dead


def test_a_wrong_password_deletes_nothing(client, conn):
    headers = {"Authorization": "Bearer " + ok(register(client, EMAIL), 201)["access_token"]}
    response = delete_me(client, headers, password="not the password")
    assert response.status_code == 403
    assert conn.execute("SELECT 1 FROM users WHERE email = %s", (EMAIL,)).fetchone()
    assert client.get("/auth/me", headers=headers).status_code == 200


def test_the_password_is_required(client):
    headers = {"Authorization": "Bearer " + ok(register(client, EMAIL), 201)["access_token"]}
    assert client.request("DELETE", "/auth/me", headers=headers).status_code == 422
    assert client.request("DELETE", "/auth/me", json={}, headers=headers).status_code == 422


def test_password_guesses_are_limited(client, conn):
    headers = {"Authorization": "Bearer " + ok(register(client, EMAIL), 201)["access_token"]}
    codes = [delete_me(client, headers, password="guess %d" % i).status_code for i in range(11)]
    assert codes == [403] * 10 + [429]
    assert delete_me(client, headers).status_code == 429  # even the right one, for a minute
    assert conn.execute("SELECT 1 FROM users WHERE email = %s", (EMAIL,)).fetchone()


def test_another_applicant_is_untouched(client, conn, me, world):
    save_profile(client, me[1], PROFILE)
    headers = {"Authorization": "Bearer " + ok(register(client, EMAIL), 201)["access_token"]}
    assert delete_me(client, headers).status_code == 204
    assert client.get("/profile", headers=me[1]).status_code == 200
    assert client.get("/applications/%d" % world["application"], headers=me[1]).status_code == 200


def test_an_administrator_cannot_delete_the_account_here(client, conn):
    admin, headers = user(conn, "admin@example.com", "administrator")
    assert delete_me(client, headers).status_code == 403
    assert conn.execute("SELECT 1 FROM users WHERE id = %s", (admin,)).fetchone()


def test_without_a_token_it_is_401(client):
    assert client.request("DELETE", "/auth/me", json={"password": PASSWORD}).status_code == 401


# --- the schema keeps deletion complete ---------------------------------------------------------

# Foreign keys that may block deleting a user, with the reason.
KEPT = {("verification_log", "admin_id"): "the audit trail names the administrator"}


def foreign_keys(conn):
    return conn.execute(
        "SELECT c.conrelid::regclass::text AS child, c.confrelid::regclass::text AS parent, "
        "c.confdeltype AS on_delete, "
        "(SELECT string_agg(a.attname, ',') FROM pg_attribute a "
        " WHERE a.attrelid = c.conrelid AND a.attnum = ANY (c.conkey)) AS columns "
        "FROM pg_constraint c "
        "WHERE c.contype = 'f' AND c.connamespace = current_schema()::regnamespace"
    ).fetchall()


def test_every_table_that_refers_to_an_account_is_deleted_with_it(conn):
    """A new table with applicant data must reach `users` through ON DELETE CASCADE, or deleting
    an account would fail or leave its rows behind. Only `KEPT` keys may block deletion."""
    keys = foreign_keys(conn)
    cascaded, changed = {"users"}, True
    while changed:
        changed = False
        for k in keys:
            if k["on_delete"] == "c" and k["parent"] in cascaded and k["child"] not in cascaded:
                cascaded.add(k["child"])
                changed = True
    blocking = {
        (k["child"], k["columns"])
        for k in keys
        if k["parent"] in cascaded and k["on_delete"] in ("a", "r")  # NO ACTION, RESTRICT
    }
    assert blocking == set(KEPT), "use ON DELETE CASCADE, or add the key to KEPT with a reason"
    assert APPLICANT_TABLES <= cascaded
    referring = {k["child"] for k in keys if k["parent"] in cascaded}
    unreached = referring - cascaded - {child for child, _ in KEPT}
    assert unreached == set(), "these tables refer to applicant data but are not deleted with it"
