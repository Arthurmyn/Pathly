from contextlib import asynccontextmanager

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import errors
from app.config import cors_origins, get_settings
from app.db import close_pool, get_conn, open_pool
from app.logging_config import configure_logging
from app.middleware import request_context
from app.routers import (
    admin,
    advisor,
    applications,
    auth,
    catalogue,
    onboarding,
    profile,
    reminder_settings,
    programmes,
    roadmap,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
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
# Added last = outermost: CORS wraps everything, so even an error answer carries its headers.
app.middleware("http")(request_context)
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins(),
    allow_credentials=False,  # tokens travel in the Authorization header, not in cookies
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID", "Retry-After"],
    max_age=600,
)
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(catalogue.router)
app.include_router(programmes.router)
app.include_router(profile.router)
app.include_router(applications.router)
app.include_router(roadmap.router)
app.include_router(reminder_settings.router)
app.include_router(onboarding.router)
app.include_router(advisor.router)


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """401, 403, 404, 409, 429, 503 and every other HTTPException, in the common format."""
    return errors.error_response(
        exc.status_code, exc.detail, request_id=errors.request_id_of(request), headers=exc.headers
    )


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    """422 without the submitted values: FastAPI would echo them, and a password is one of them."""
    detail = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
    return errors.error_response(
        422,
        jsonable_encoder(detail),
        request_id=errors.request_id_of(request),
        message="The request is invalid",
    )


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    """Safety net for an error that escapes the request middleware. No exception text."""
    return errors.error_response(500, request_id=errors.request_id_of(request))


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
