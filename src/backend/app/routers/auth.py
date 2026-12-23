import re
from typing import Optional

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg import errors
from pydantic import BaseModel, Field, SecretStr, field_validator

from app import ratelimit
from app.config import Settings, get_settings
from app.db import get_conn
from app.repositories.users import User, UserRepository
from app.security import (
    DUMMY_HASH,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])

# The same shape the database accepts in users.email.
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_bearer = HTTPBearer(auto_error=False)


class RegisterRequest(BaseModel):
    email: str = Field(max_length=254)
    # SecretStr keeps the password out of repr() and of any log line that prints the model.
    password: SecretStr = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def _normalise_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not _EMAIL.match(value):
            raise ValueError("Enter a valid e-mail address")
        return value


class LoginRequest(BaseModel):
    # Not validated further: anything that is not a known account is the same 401.
    email: str = Field(max_length=254)
    password: SecretStr = Field(max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds
    user: User


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def _token_for(user: User, settings: Settings) -> TokenResponse:
    token = create_access_token(
        user.id, user.role, settings.jwt_secret, settings.access_token_minutes
    )
    return TokenResponse(
        access_token=token, expires_in=settings.access_token_minutes * 60, user=user
    )


def limit_auth(request: Request, settings: Settings = Depends(get_settings)) -> None:
    """At most `rate_limit_auth_per_minute` registrations and logins per client address per
    minute, counted together (429 after)."""
    ratelimit.enforce("auth", ratelimit.client_key(request), settings.rate_limit_auth_per_minute)


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_auth)],
)
def register(
    body: RegisterRequest,
    conn: psycopg.Connection = Depends(get_conn),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    """Create an applicant account and sign it in. The role is never taken from the request."""
    password_hash = hash_password(body.password.get_secret_value())
    try:
        with conn.transaction():  # a savepoint: a duplicate does not poison the connection
            user = UserRepository(conn).add(body.email, password_hash)
    except errors.UniqueViolation:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="An account with this e-mail exists"
        ) from None
    return _token_for(user, settings)


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(limit_auth)])
def login(
    body: LoginRequest,
    conn: psycopg.Connection = Depends(get_conn),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    """Exchange an e-mail and password for a short-lived token."""
    account = UserRepository(conn).get_credentials(body.email.strip().lower())
    password = body.password.get_secret_value()
    # Always run one hash check, so an unknown e-mail and a wrong password look the same.
    valid = verify_password(password, account.password_hash if account else DUMMY_HASH)
    if account is None or not valid:
        raise _unauthorized("Incorrect e-mail or password")
    return _token_for(User(**account.model_dump(exclude={"password_hash"})), settings)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
    conn: psycopg.Connection = Depends(get_conn),
    settings: Settings = Depends(get_settings),
) -> User:
    """Dependency for protected endpoints: the account behind a valid bearer token."""
    if credentials is None:
        raise _unauthorized("Not authenticated")
    claims = decode_access_token(credentials.credentials, settings.jwt_secret)
    if claims is None or not str(claims["sub"]).isdigit():
        raise _unauthorized("Invalid or expired token")
    user = UserRepository(conn).get(int(claims["sub"]))
    if user is None:
        raise _unauthorized("Invalid or expired token")
    return user


ROLES = ("applicant", "administrator")


def require_roles(*roles: str):
    """Build a dependency that lets only accounts with one of `roles` through.

    401 if the request has no valid token (from get_current_user), 403 if the account's role is
    not allowed. The role is read from the database on each request, not from the token, so a
    changed role applies at once. The allowed roles are kept on the function for the route audit
    in tests/backend/test_access_control.py.
    """
    if not roles or not set(roles) <= set(ROLES):
        raise ValueError("Roles must be a non-empty subset of %s" % (ROLES,))

    def guard(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Your role cannot do this"
            )
        return user

    guard.allowed_roles = frozenset(roles)
    return guard


require_any_role = require_roles(*ROLES)
require_administrator = require_roles("administrator")


@router.get("/me", response_model=User)
def me(user: User = Depends(require_any_role)) -> User:
    """The signed-in account."""
    return user
