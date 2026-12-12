import os
from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings, read from environment variables (and an optional .env file)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # No default on purpose: credentials must come from the environment, never from the code.
    database_url: str
    db_pool_min_size: int = 1
    db_pool_max_size: int = 5

    # Signing key of the access tokens. Also no default; generate one with
    # `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`.
    jwt_secret: str
    access_token_minutes: int = 30

    @field_validator("jwt_secret")
    @classmethod
    def _jwt_secret_is_real(cls, value: str) -> str:
        if len(value) < 32 or value.startswith("change-me"):
            raise ValueError("JWT_SECRET must be a random string of at least 32 characters")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()


def cors_origins() -> List[str]:
    """Browser origins allowed to call the API, from CORS_ORIGINS (comma-separated).

    Read separately from Settings because the middleware is set up when the module is imported,
    before the database settings are needed. Empty means no cross-origin access, which is right
    for local use behind the same host. A wildcard is refused: list the frontend's origins.
    """
    origins = [o.strip().rstrip("/") for o in os.environ.get("CORS_ORIGINS", "").split(",")]
    origins = [o for o in origins if o]
    for origin in origins:
        if not origin.startswith(_ALLOWED_ORIGIN_PREFIXES):
            raise ValueError("CORS_ORIGINS takes https or localhost origins, not %r" % origin)
    return origins


_ALLOWED_ORIGIN_PREFIXES = ("https://", "http://localhost", "http://127.0.0.1")
