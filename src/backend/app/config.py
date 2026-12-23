import os
import re
from functools import lru_cache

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

    # Requests allowed per minute (DIP-51): per client address on register and login, per account
    # on the advisor. 0 turns a limit off.
    rate_limit_auth_per_minute: int = 10
    rate_limit_advisor_per_minute: int = 20

    @field_validator("jwt_secret")
    @classmethod
    def _jwt_secret_is_real(cls, value: str) -> str:
        if len(value) < 32 or value.startswith("change-me"):
            raise ValueError("JWT_SECRET must be a random string of at least 32 characters")
        return value


def cors_origins() -> list:
    """The origins allowed to call the API from a browser: FRONTEND_ORIGIN, one or several
    comma-separated, each like http://localhost:3000. Only these; "*" is refused. Read from the
    environment when the app is built, which needs neither the database nor the secret."""
    raw = os.environ.get("FRONTEND_ORIGIN", "http://localhost:3000")
    origins = [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]
    for origin in origins:
        if not re.fullmatch(r"https?://[A-Za-z0-9.-]+(:\d{1,5})?", origin):
            raise ValueError("FRONTEND_ORIGIN must list origins like http://localhost:3000")
    if not origins:
        raise ValueError("FRONTEND_ORIGIN must not be empty")
    return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()
