"""Deployment settings: CORS for the hosted frontend, and the container files."""

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import cors_origins
from app.main import allow_origins

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = "https://pathly.vercel.app"


@pytest.mark.parametrize(
    "value, expected",
    [
        (None, []),
        ("", []),
        (FRONTEND, [FRONTEND]),
        (
            " https://a.example/ , http://localhost:3000,, ",
            ["https://a.example", "http://localhost:3000"],
        ),
    ],
)
def test_cors_origins_are_read_from_the_environment(monkeypatch, value, expected):
    if value is None:
        monkeypatch.delenv("CORS_ORIGINS", raising=False)
    else:
        monkeypatch.setenv("CORS_ORIGINS", value)
    assert cors_origins() == expected


@pytest.mark.parametrize("value", ["*", "http://pathly.example", "pathly.vercel.app"])
def test_a_wildcard_or_plain_http_origin_is_refused(monkeypatch, value):
    monkeypatch.setenv("CORS_ORIGINS", value)
    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        cors_origins()


def _client(origins):
    app = FastAPI()
    allow_origins(app, origins)

    @app.get("/ping")
    def ping():
        return {"ok": True}

    return TestClient(app)


def _preflight(client, origin):
    return client.options(
        "/ping",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Authorization",
        },
    )


def test_the_frontend_origin_may_call_the_api_with_a_token():
    client = _client([FRONTEND])
    response = _preflight(client, FRONTEND)
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == FRONTEND
    assert "authorization" in response.headers["access-control-allow-headers"].lower()
    assert "access-control-allow-credentials" not in response.headers
    simple = client.get("/ping", headers={"Origin": FRONTEND})
    assert simple.headers["access-control-allow-origin"] == FRONTEND


def test_another_origin_gets_no_cors_headers():
    client = _client([FRONTEND])
    assert "access-control-allow-origin" not in _preflight(client, "https://evil.example").headers
    assert (
        "access-control-allow-origin"
        not in client.get("/ping", headers={"Origin": "https://evil.example"}).headers
    )


def test_without_origins_there_is_no_cross_origin_access():
    client = _client([])
    assert (
        "access-control-allow-origin"
        not in client.get("/ping", headers={"Origin": FRONTEND}).headers
    )


def test_the_image_contains_the_migrations_and_no_env_files():
    ignored = (ROOT / "src/backend/.dockerignore").read_text().split()
    assert "db/" not in ignored and ".env" in ignored
    dockerfile = (ROOT / "src/backend/Dockerfile").read_text()
    assert "COPY db/migrations ./db/migrations" in dockerfile
    assert "USER pathly" in dockerfile


def test_render_blueprint_keeps_secrets_out_of_the_repository():
    blueprint = (ROOT / "render.yaml").read_text()
    for key in ("DATABASE_URL", "CORS_ORIGINS"):
        block = blueprint.split("key: %s" % key, 1)[1].split("- key:", 1)[0]
        assert "sync: false" in block and "value:" not in block
    jwt = blueprint.split("key: JWT_SECRET", 1)[1].split("- key:", 1)[0]
    assert "generateValue: true" in jwt
