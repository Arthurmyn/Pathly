from contextlib import asynccontextmanager
from typing import List

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.config import cors_origins, get_settings
from app.db import close_pool, get_conn, open_pool
from app.routers import admin, applications, auth, catalogue, profile, programmes


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    open_pool(settings.database_url, settings.db_pool_min_size, settings.db_pool_max_size)
    try:
        yield
    finally:
        close_pool()


app = FastAPI(
    title="Pathly API",
    version="0.1.0",
    description="Verified admission requirements, eligibility analysis and roadmaps.",
    lifespan=lifespan,
)


def allow_origins(app: FastAPI, origins: List[str]) -> None:
    """Let the frontend on another host (Vercel) call the API. Tokens travel in the
    Authorization header, not in cookies, so credentials are not allowed."""
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
            allow_headers=["Authorization", "Content-Type"],
            allow_credentials=False,
            max_age=600,
        )


allow_origins(app, cors_origins())
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(catalogue.router)
app.include_router(programmes.router)
app.include_router(profile.router)
app.include_router(applications.router)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    """422 without the submitted values: FastAPI would echo them, and a password is one of them."""
    errors = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content=jsonable_encoder({"detail": errors}))


@app.get("/health", tags=["health"])
def health() -> dict:
    """Liveness: the application is running. Does not touch the database."""
    return {"status": "ok"}


@app.get("/health/db", tags=["health"])
def health_db(conn: psycopg.Connection = Depends(get_conn)) -> dict:
    """Readiness: the application can run a query on the database."""
    try:
        conn.execute("SELECT 1")
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Database is not reachable") from exc
    return {"status": "ok", "database": "up"}
