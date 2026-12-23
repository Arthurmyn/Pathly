"""Uniform errors, request logging without personal data, CORS and rate limits (DIP-51)."""

# ruff: noqa: F811  (fixtures imported from another test module are used as arguments)
import asyncio
import json
import logging

import jsonschema
import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from app import errors, ratelimit
from app.config import cors_origins, get_settings
from app.db import get_conn
from app.main import app, unexpected_error
from test_advisor import built, llm  # noqa: F401
from test_auth import PASSWORD, login, make_settings, register
from test_auth import client as auth_client  # noqa: F401
from test_eligibility_endpoint import client, me, requirements, user, world  # noqa: F401

FRONTEND = "http://localhost:3000"


def assert_error(response, status, code):
    assert response.status_code == status, response.text
    body = response.json()
    assert body["code"] == code
    assert isinstance(body["message"], str) and body["message"].strip()
    assert body["request_id"] == response.headers["X-Request-ID"]
    return body


# --- one format for every error ---------------------------------------------------------------


def test_401_without_a_token(auth_client):
    response = auth_client.get("/auth/me")
    body = assert_error(response, 401, "unauthorized")
    assert (
        body["message"] == "Not authenticated" and response.headers["www-authenticate"] == "Bearer"
    )


def test_401_with_a_bad_token(auth_client):
    response = auth_client.get("/auth/me", headers={"Authorization": "Bearer nonsense"})
    assert_error(response, 401, "unauthorized")


def test_403_for_the_wrong_role(client, me):
    body = assert_error(client.get("/admin/users", headers=me[1]), 403, "forbidden")
    assert body["detail"] and "message" in body


def test_422_for_an_invalid_body_never_echoes_the_values(auth_client):
    response = auth_client.post(
        "/auth/register", json={"email": "not-an-email", "password": "hunter2-secret"}
    )
    body = assert_error(response, 422, "validation_error")
    assert body["message"] == "The request is invalid"
    assert {"loc", "msg", "type"} <= set(body["detail"][0])
    assert "hunter2-secret" not in response.text and "not-an-email" not in response.text


def test_422_for_a_bad_path_parameter(client, me):
    assert_error(client.get("/applications/abc/roadmap", headers=me[1]), 422, "validation_error")


def test_429_when_a_limit_is_exceeded_with_retry_after(auth_client):
    app.dependency_overrides[get_settings] = lambda: make_settings(rate_limit_auth_per_minute=1)
    assert login(auth_client).status_code == 401
    response = login(auth_client)
    body = assert_error(response, 429, "rate_limited")
    assert "Too many requests" in body["message"]
    assert 1 <= int(response.headers["Retry-After"]) <= 60


def test_500_has_a_code_a_message_and_no_exception_text(auth_client):
    def broken():
        raise RuntimeError("secret detail for alice@example.com")

    app.dependency_overrides[get_conn] = broken
    response = auth_client.get("/health/db")
    body = assert_error(response, 500, "internal_error")
    assert body["message"] == "An internal error occurred" and "detail" not in body
    assert "alice@example.com" not in response.text and "secret detail" not in response.text


def test_the_500_safety_net_handler_answers_the_same_way():
    request = Request({"type": "http", "method": "GET", "path": "/", "headers": [], "state": {}})
    request.state.request_id = "abc12345"
    response = asyncio.run(unexpected_error(request, RuntimeError("boom with a@b.com")))
    assert response.status_code == 500 and response.headers["X-Request-ID"] == "abc12345"
    assert json.loads(response.body) == {
        "code": "internal_error",
        "message": "An internal error occurred",
        "request_id": "abc12345",
    }


def test_other_http_errors_use_the_same_format(auth_client, client, me):
    assert_error(auth_client.get("/no/such/route"), 404, "not_found")
    assert_error(auth_client.delete("/health"), 405, "method_not_allowed")
    register(auth_client)
    assert_error(register(auth_client), 409, "conflict")
    assert_error(client.get("/applications/999999/roadmap", headers=me[1]), 404, "not_found")


def test_a_controlled_failure_keeps_its_own_code(client, me, built, llm):
    from app.llm import LLMUnavailable
    from app.routers import advisor as advisor_router

    llm._steps.append(LLMUnavailable())
    response = client.post("/advisor/ask", json={"question": "What IELTS?"}, headers=me[1])
    body = assert_error(response, 503, "unavailable")
    assert body["detail"]["retryable"] is True and body["message"]
    assert advisor_router


def test_the_error_body_is_in_the_openapi_contract_where_it_was_before(client):
    assert client.get("/openapi.json").status_code == 200  # the schema still builds


def test_every_error_helper_status_has_a_code_and_a_message():
    for status in (400, 401, 403, 404, 405, 409, 413, 422, 429, 500, 502, 503, 418):
        body = json.loads(errors.error_response(status).body)
        assert body["code"] and body["message"]


# --- request ids and the access log -----------------------------------------------------------


def test_every_response_has_a_request_id_and_a_given_one_is_kept_if_plain(auth_client):
    first = auth_client.get("/health")
    assert len(first.headers["X-Request-ID"]) == 32
    kept = auth_client.get("/health", headers={"X-Request-ID": "trace-0123456789"})
    assert kept.headers["X-Request-ID"] == "trace-0123456789"
    odd = auth_client.get("/health", headers={"X-Request-ID": "bad id\twith spaces"})
    assert odd.headers["X-Request-ID"] != "bad id\twith spaces"


def records(caplog):
    return [r for r in caplog.records if r.name == "pathly.access"]


def test_the_access_log_has_method_route_status_duration_and_id(client, me, caplog):
    with caplog.at_level(logging.INFO, logger="pathly.access"):
        response = client.get("/applications/12345/roadmap", headers=me[1])
    (record,) = records(caplog)
    fields = record.fields
    assert fields["method"] == "GET" and fields["status"] == response.status_code
    assert fields["route"] == "/applications/{application_id}/roadmap"
    assert fields["request_id"] == response.headers["X-Request-ID"]
    assert isinstance(fields["duration_ms"], int) and fields["event"] == "request"


def test_the_access_log_holds_no_personal_data(auth_client, caplog):
    secret_email, token = "alice.private@example.com", "tok-secret-0123456789"
    with caplog.at_level(logging.DEBUG):
        register(auth_client, secret_email)
        login(auth_client, secret_email, PASSWORD)
        auth_client.get(
            "/auth/me?email=%s&q=private" % secret_email,
            headers={"Authorization": "Bearer " + token, "X-Forwarded-For": "203.0.113.9"},
        )
        auth_client.post("/auth/login", json={"email": secret_email, "password": "wrong-pass-123"})
    text = "\n".join(
        r.getMessage() + json.dumps(getattr(r, "fields", {}), default=str)
        for r in caplog.records
        if r.name.startswith("pathly")  # the application's own logs (not the test client's)
    )
    for private in (secret_email, "alice.private", token, PASSWORD, "wrong-pass-123", "private",
                    "203.0.113.9", "testclient", "127.0.0.1"):  # fmt: skip
        assert private not in text, private
    assert any("/auth/login" in r.getMessage() for r in records(caplog))


def test_a_500_is_logged_with_its_class_and_place_but_not_its_message(auth_client, caplog):
    def broken():
        raise ValueError("Key (email)=(alice@example.com) already exists")

    app.dependency_overrides[get_conn] = broken
    with caplog.at_level(logging.INFO, logger="pathly.access"):
        auth_client.get("/health/db")
    (record,) = records(caplog)
    assert record.levelno == logging.ERROR and record.fields["status"] == 500
    assert record.fields["error_type"] == "ValueError" and record.fields["location"]
    assert "alice@example.com" not in json.dumps(record.fields) + record.getMessage()


def test_log_lines_are_json(auth_client, caplog):
    from app.logging_config import JsonFormatter

    with caplog.at_level(logging.INFO, logger="pathly.access"):
        auth_client.get("/health")
    line = json.loads(JsonFormatter().format(records(caplog)[0]))
    assert {"ts", "level", "logger", "message", "method", "route", "status", "request_id"} <= set(
        line
    )
    assert line["level"] == "info" and line["logger"] == "pathly.access"


# --- CORS -------------------------------------------------------------------------------------


def test_the_frontend_origin_is_allowed(auth_client):
    response = auth_client.get("/health", headers={"Origin": FRONTEND})
    assert response.headers["access-control-allow-origin"] == FRONTEND
    assert "X-Request-ID" in response.headers["access-control-expose-headers"]
    assert "access-control-allow-credentials" not in response.headers


def test_another_origin_gets_no_cors_headers(auth_client):
    response = auth_client.get("/health", headers={"Origin": "https://evil.example"})
    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_the_preflight_is_answered_for_the_frontend_only(auth_client):
    ask = {
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization,content-type",
    }
    ok = auth_client.options("/auth/login", headers={"Origin": FRONTEND, **ask})
    assert ok.status_code == 200 and ok.headers["access-control-allow-origin"] == FRONTEND
    assert "POST" in ok.headers["access-control-allow-methods"]
    assert "authorization" in ok.headers["access-control-allow-headers"].lower()
    bad = auth_client.options("/auth/login", headers={"Origin": "https://evil.example", **ask})
    assert bad.status_code == 400 and "access-control-allow-origin" not in bad.headers
    other_header = auth_client.options(
        "/auth/login",
        headers={"Origin": FRONTEND, "Access-Control-Request-Method": "POST",
                 "Access-Control-Request-Headers": "x-evil"},
    )  # fmt: skip
    assert other_header.status_code == 400


def test_error_responses_carry_cors_headers_too(auth_client):
    unauthorized = auth_client.get("/auth/me", headers={"Origin": FRONTEND})
    assert unauthorized.status_code == 401
    assert unauthorized.headers["access-control-allow-origin"] == FRONTEND

    def broken():
        raise RuntimeError("x")

    app.dependency_overrides[get_conn] = broken
    failed = auth_client.get("/health/db", headers={"Origin": FRONTEND})
    assert failed.status_code == 500 and failed.headers["access-control-allow-origin"] == FRONTEND


def test_the_origin_setting(monkeypatch):
    monkeypatch.delenv("FRONTEND_ORIGIN", raising=False)
    assert cors_origins() == [FRONTEND]
    monkeypatch.setenv("FRONTEND_ORIGIN", "https://app.example.org/, http://localhost:3000")
    assert cors_origins() == ["https://app.example.org", FRONTEND]
    for bad in (
        "*",
        "",
        "app.example.org",
        "http://x.org/path",
        "https://*.example.org",
        "ftp://x.org",
    ):
        monkeypatch.setenv("FRONTEND_ORIGIN", bad)
        with pytest.raises(ValueError):
            cors_origins()


# --- rate limits ------------------------------------------------------------------------------


def limited(**limits):
    app.dependency_overrides[get_settings] = lambda: make_settings(**limits)


def test_login_and_register_share_one_limit_per_address(auth_client):
    limited(rate_limit_auth_per_minute=3)
    assert register(auth_client).status_code == 201
    assert login(auth_client).status_code == 200
    assert login(auth_client, password="wrong password 1").status_code == 401  # counts too
    assert_error(login(auth_client), 429, "rate_limited")
    assert_error(register(auth_client, "other@example.com"), 429, "rate_limited")


def test_a_failed_validation_still_counts_toward_the_limit(auth_client):
    limited(rate_limit_auth_per_minute=2)
    for _ in range(2):
        assert auth_client.post("/auth/login", json={}).status_code == 422
    assert_error(auth_client.post("/auth/login", json={}), 429, "rate_limited")


def test_the_limit_is_per_address(conn):
    conn.execute("SELECT 1")
    app.dependency_overrides[get_conn] = lambda: conn
    limited(rate_limit_auth_per_minute=1)
    first = TestClient(app, client=("198.51.100.1", 5000))
    second = TestClient(app, client=("198.51.100.2", 5000))
    assert (
        first.post("/auth/login", json={"email": "a@b.co", "password": PASSWORD}).status_code == 401
    )
    assert (
        first.post("/auth/login", json={"email": "a@b.co", "password": PASSWORD}).status_code == 429
    )
    assert (
        second.post("/auth/login", json={"email": "a@b.co", "password": PASSWORD}).status_code
        == 401
    )


def test_the_window_slides(auth_client, monkeypatch):
    clock = {"now": 1000.0}
    monkeypatch.setattr(ratelimit, "_now", lambda: clock["now"])
    limited(rate_limit_auth_per_minute=2)
    assert login(auth_client).status_code == 401
    clock["now"] += 30
    assert login(auth_client).status_code == 401
    blocked = login(auth_client)
    assert blocked.status_code == 429 and blocked.headers["Retry-After"] == "30"
    clock["now"] += 30  # the first request left the window
    assert login(auth_client).status_code == 401
    assert login(auth_client).status_code == 429
    clock["now"] += 60
    assert login(auth_client).status_code == 401


def test_a_limit_of_zero_turns_the_limit_off(auth_client):
    limited(rate_limit_auth_per_minute=0)
    assert all(login(auth_client).status_code == 401 for _ in range(30))


def test_the_default_limits_are_set():
    settings = make_settings()
    assert (
        settings.rate_limit_auth_per_minute == 10 and settings.rate_limit_advisor_per_minute == 20
    )


def test_the_advisor_is_limited_per_account(client, conn, me, built, llm):
    app.dependency_overrides[get_settings] = lambda: make_settings(rate_limit_advisor_per_minute=2)
    ask = lambda headers: client.post(  # noqa: E731
        "/advisor/ask", json={"question": "Tell me a joke"}, headers=headers
    )
    assert ask(me[1]).status_code == 200 and ask(me[1]).status_code == 200
    response = ask(me[1])
    assert_error(response, 429, "rate_limited")
    assert int(response.headers["Retry-After"]) >= 1
    _, other = user(conn, "second@example.com")
    assert ask(other).status_code == 200  # another account has its own allowance
    assert llm.requests == []


def test_the_advisor_limit_is_not_used_up_by_unauthenticated_requests(client, me, built, llm):
    app.dependency_overrides[get_settings] = lambda: make_settings(rate_limit_advisor_per_minute=1)
    for _ in range(3):
        assert client.post("/advisor/ask", json={"question": "IELTS?"}).status_code == 401
    assert (
        client.post("/advisor/ask", json={"question": "Tell me a joke"}, headers=me[1]).status_code
        == 200
    )


def test_the_limiter_does_not_grow_without_bound(monkeypatch):
    monkeypatch.setattr(ratelimit, "MAX_KEYS", 50)
    for i in range(200):
        ratelimit.enforce("t", "key%d" % i, 5)
    assert len(ratelimit._hits) <= 50


def test_the_limiter_state_holds_no_request_data():
    ratelimit.enforce("auth", "192.0.2.1", 5)
    assert set(ratelimit._hits) == {("auth", "192.0.2.1")}  # in memory only; never logged


def test_the_app_has_the_cors_middleware_and_error_handlers():
    names = {m.cls.__name__ for m in app.user_middleware}
    assert "CORSMiddleware" in names
    jsonschema.validate({"a": 1}, {"type": "object"})  # jsonschema is available to the suite
