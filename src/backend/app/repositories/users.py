from datetime import datetime
from typing import List, Optional

import psycopg
from pydantic import BaseModel


class User(BaseModel):
    """The public view of an account. It has no password hash, so it cannot leak one."""

    id: int
    email: str
    role: str
    created_at: datetime


class UserCredentials(User):
    """An account with its password hash. Only the sign-in code uses this."""

    password_hash: Optional[str] = None


_USER = "id, email, role, created_at"


class UserRepository:
    """Plain SQL access to the users table; e-mails are stored in lower case."""

    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def add(self, email: str, password_hash: str, role: str = "applicant") -> User:
        """Insert an account. Raises psycopg.errors.UniqueViolation if the e-mail is taken."""
        row = self._conn.execute(
            "INSERT INTO users (email, password_hash, role) VALUES (%s, %s, %s) RETURNING " + _USER,
            (email, password_hash, role),
        ).fetchone()
        return User(**row)

    def get(self, user_id: int) -> Optional[User]:
        row = self._conn.execute(
            "SELECT " + _USER + " FROM users WHERE id = %s", (user_id,)
        ).fetchone()
        return User(**row) if row else None

    def list_all(self) -> List[User]:
        rows = self._conn.execute("SELECT " + _USER + " FROM users ORDER BY id").fetchall()
        return [User(**row) for row in rows]

    def get_credentials(self, email: str) -> Optional[UserCredentials]:
        row = self._conn.execute(
            "SELECT " + _USER + ", password_hash FROM users WHERE email = %s", (email,)
        ).fetchone()
        return UserCredentials(**row) if row else None
