"""Registration, login and JWT authentication (DIP-27)."""
import logging
import time

import jwt
import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.db import get_conn
from app.main import app
from app.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

SECRET = "test-secret-" + "x" * 32
PASSWORD = "correct horse battery"


def make_settings(**changes) -> Settings:
    values = {"database_url": "postgresql://unused", "jwt_secret": SECRET}
    values.update(changes)
    return Settings(**values)


@pytest.fixture
def client(conn):
    # Open the transaction first: a transaction block inside it is then a savepoint, so the
    # fixture's rollback also removes what the endpoints wrote.
    conn.execute("SELECT 1")
    app.dependency_overrides[get_conn] = lambda: conn
    app.dependency_overrides[get_settings] = lambda: make_settings()
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def register(client, email="Applicant@Example.com", password=PASSWORD):
    return client.post("/auth/register", json={"email": email, "password": password})


def login(client, email="applicant@example.com", password=PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


# --- password hashing and tokens (no database) ---------------------------------------------------


def test_hash_is_salted_and_verifies():
    first, second = hash_password(PASSWORD), hash_password(PASSWORD)
    assert first != second  # a fresh salt each time
    assert PASSWORD not in first
    assert verify_password(PASSWORD, first) and verify_password(PASSWORD, second)
    assert not verify_password("wrong password", first)


@pytest.mark.parametrize("stored", [None, "", "plain", "bcrypt$1$2$3$a$b", "scrypt$x$8$3$!!$!!"])
def test_a_missing_or_malformed_hash_never_verifies(stored):
    assert verify_password(PASSWORD, stored) is False


def test_token_round_trip_carries_subject_role_and_expiry():
    token = create_access_token(7, "applicant", SECRET, 30)
    claims = decode_access_token(token, SECRET)
    assert claims["sub"] == "7" and claims["role"] == "applicant"
    assert 29 * 60 <= claims["exp"] - int(time.time()) <= 30 * 60


def test_bad_tokens_are_refused():
    now = int(time.time())
    good = create_access_token(1, "applicant", SECRET, 30)
    expired = jwt.encode({"sub": "1", "iat": now - 120, "exp": now - 60}, SECRET, "HS256")
    other_key = create_access_token(1, "applicant", "another-secret-" + "y" * 32, 30)
    unsigned = jwt.encode({"sub": "1", "iat": now, "exp": now + 60}, None, algorithm="none")
    no_expiry = jwt.encode({"sub": "1", "iat": now}, SECRET, "HS256")
    assert decode_access_token(good, SECRET) is not None
    for token in (expired, other_key, unsigned, no_expiry, good[:-2] + "xx", "not-a-token"):
        assert decode_access_token(token, SECRET) is None


@pytest.mark.parametrize("secret", ["short", "change-me", "change-me-" + "x" * 40])
def test_a_weak_or_placeholder_jwt_secret_is_rejected(secret):
    with pytest.raises(ValueError):
        make_settings(jwt_secret=secret)


# --- POST /auth/register -------------------------------------------------------------------------


def test_register_returns_a_token_and_the_new_applicant(client):
    response = register(client)
    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer" and body["expires_in"] == 30 * 60
    assert body["user"]["email"] == "applicant@example.com"  # stored in lower case
    assert body["user"]["role"] == "applicant"
    assert decode_access_token(body["access_token"], SECRET)["sub"] == str(body["user"]["id"])


def test_register_stores_a_salted_hash_not_the_password(client, conn):
    register(client)
    stored = conn.execute("SELECT password_hash FROM users").fetchone()["password_hash"]
    assert stored.startswith("scrypt$") and PASSWORD not in stored
    assert verify_password(PASSWORD, stored)


def test_register_ignores_a_role_sent_by_the_client(client):
    response = client.post(
        "/auth/register",
        json={"email": "boss@example.com", "password": PASSWORD, "role": "administrator"},
    )
    assert response.status_code == 201
    assert response.json()["user"]["role"] == "applicant"


def test_register_twice_with_the_same_email_is_a_conflict(client):
    assert register(client).status_code == 201
    assert register(client, email="APPLICANT@example.com").status_code == 409
    assert login(client).status_code == 200  # the connection is still usable


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "not-an-email", "password": PASSWORD},
        {"email": "a@example.com", "password": "abc1234"},
        {"email": "a@example.com", "password": "x" * 129},
        {"email": "a@example.com"},
    ],
)
def test_register_rejects_invalid_input_without_echoing_it(client, payload):
    response = client.post("/auth/register", json=payload)
    assert response.status_code == 422
    assert payload.get("password", "\0") not in response.text


# --- POST /auth/login ----------------------------------------------------------------------------


def test_login_with_valid_credentials_returns_a_token(client):
    register(client)
    response = login(client, email="  APPLICANT@example.com ")
    assert response.status_code == 200
    body = response.json()
    assert decode_access_token(body["access_token"], SECRET)["role"] == "applicant"
    assert body["user"]["email"] == "applicant@example.com"


@pytest.mark.parametrize(
    "email, password",
    [
        ("applicant@example.com", "wrong password"),
        ("nobody@example.com", PASSWORD),
        ("not-an-email", PASSWORD),
        ("applicant@example.com", ""),
    ],
)
def test_login_with_invalid_credentials_is_401_with_one_message(client, email, password):
    register(client)
    response = login(client, email, password)
    assert response.status_code == 401
    body = response.json()
    assert (body["code"], body["message"]) == ("unauthorized", "Incorrect e-mail or password")
    assert body["detail"] == "Incorrect e-mail or password"
    assert response.headers["www-authenticate"] == "Bearer"


def test_an_account_without_a_password_cannot_sign_in(client, conn):
    conn.execute("INSERT INTO users (email, role) VALUES ('legacy@example.com', 'applicant')")
    assert login(client, "legacy@example.com", PASSWORD).status_code == 401


# --- protected endpoint and secrets --------------------------------------------------------------


def test_me_returns_the_account_for_a_valid_token(client):
    token = register(client).json()["access_token"]
    response = client.get("/auth/me", headers={"Authorization": "Bearer " + token})
    assert response.status_code == 200
    assert response.json()["email"] == "applicant@example.com"


def test_me_is_401_without_a_token_or_with_a_bad_one(client):
    token = register(client).json()["access_token"]
    assert client.get("/auth/me").status_code == 401
    for bad in ("garbage", token[:-2] + "xx"):
        assert client.get("/auth/me", headers={"Authorization": "Bearer " + bad}).status_code == 401


def test_me_is_401_for_an_expired_token_and_for_a_deleted_account(client, conn):
    body = register(client).json()
    expired = create_access_token(body["user"]["id"], "applicant", SECRET, -1)
    assert client.get("/auth/me", headers={"Authorization": "Bearer " + expired}).status_code == 401
    conn.execute("DELETE FROM users")
    token = body["access_token"]
    assert client.get("/auth/me", headers={"Authorization": "Bearer " + token}).status_code == 401


def test_no_response_contains_a_password_or_hash_and_nothing_is_logged(client, caplog):
    caplog.set_level(logging.DEBUG)
    responses = [register(client), login(client), login(client, password="wrong password")]
    token = responses[0].json()["access_token"]
    responses.append(client.get("/auth/me", headers={"Authorization": "Bearer " + token}))
    for response in responses:
        assert "password" not in response.text.lower().replace("e-mail or password", "")
        assert "scrypt" not in response.text
    assert PASSWORD not in caplog.text and "wrong password" not in caplog.text
    assert "scrypt$" not in caplog.text
