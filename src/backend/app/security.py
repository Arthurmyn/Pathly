"""Password hashing and JWT access tokens. Pure functions, no database and no logging."""
import base64
import hashlib
import hmac
import secrets
import time
from typing import Optional

import jwt

# scrypt cost: one of the combinations OWASP lists as a minimum (N=2**15, r=8, p=3), about 32 MB
# of memory per hash. The values are stored with each hash, so they can be raised later.
_N = 2**15
_R = 8
_P = 3
_SALT_BYTES = 16
_KEY_BYTES = 32
_MAXMEM = 128 * _N * _R * 2

JWT_ALGORITHM = "HS256"


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=_KEY_BYTES, maxmem=_MAXMEM
    )


def hash_password(password: str) -> str:
    """Return `scrypt$N$r$p$salt$hash` with a fresh random salt; the parameters travel with it."""
    salt = secrets.token_bytes(_SALT_BYTES)
    digest = _scrypt(password, salt, _N, _R, _P)
    return "scrypt$%d$%d$%d$%s$%s" % (_N, _R, _P, _b64(salt), _b64(digest))


def verify_password(password: str, stored: Optional[str]) -> bool:
    """Constant-time check. False for a missing or malformed hash instead of raising."""
    if not stored:
        return False
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = base64.b64decode(digest)
        actual = _scrypt(password, base64.b64decode(salt), int(n), int(r), int(p))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


# Verified against when the e-mail is unknown, so a miss costs the same time as a wrong password.
DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


def create_access_token(user_id: int, role: str, secret: str, expires_minutes: int) -> str:
    now = int(time.time())
    claims = {"sub": str(user_id), "role": role, "iat": now, "exp": now + expires_minutes * 60}
    return jwt.encode(claims, secret, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str, secret: str) -> Optional[dict]:
    """Return the claims of a valid, unexpired token signed with `secret`; otherwise None."""
    try:
        return jwt.decode(
            token,
            secret,
            algorithms=[JWT_ALGORITHM],  # a fixed list: tokens with alg "none" are refused
            options={"require": ["exp", "iat", "sub"]},
        )
    except jwt.PyJWTError:
        return None
