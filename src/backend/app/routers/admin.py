from typing import List

import psycopg
from fastapi import APIRouter, Depends

from app.db import get_conn
from app.repositories.users import User, UserRepository
from app.routers.auth import require_administrator

# The guard sits on the router, so every route added here is administrator-only by default.
router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_administrator)])


@router.get("/users", response_model=List[User])
def list_users(conn: psycopg.Connection = Depends(get_conn)) -> List[User]:
    """All accounts (no password hashes). Administrator only."""
    return UserRepository(conn).list_all()
