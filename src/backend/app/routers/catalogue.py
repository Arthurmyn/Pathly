"""Administrator API for the catalogue (DIP-34): create, read, update and delete universities,
sources, programmes, requirements and deadlines. Administrator only.

Answers: 404 for an unknown id, 409 for a duplicate, for a record that other records depend on
(delete, or change of a source's URL or tier) and for a status move that is not allowed, 422 for
invalid input or a reference to a record that does not exist. Nothing is written on an error.
"""

from contextlib import contextmanager
from typing import Any, Dict, List, Optional

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.exceptions import RequestValidationError
from psycopg import errors
from pydantic import ValidationError

from app.db import get_conn
from app.domain.verification import TransitionError
from app.repositories.users import User
from app.routers.auth import require_administrator
from app.schemas.catalogue import (
    DeadlineFields,
    DeadlineOut,
    DeadlinePatch,
    ProgrammeDetail,
    ProgrammeIn,
    ProgrammeOut,
    ProgrammePatch,
    RequirementFields,
    RequirementOut,
    RequirementPatch,
    SourceIn,
    SourceOut,
    SourcePatch,
    UniversityIn,
    UniversityOut,
    UniversityPatch,
)
from app.services.catalogue import CatalogueService, InUse, NotFound

# The guard sits on the router, so every route added here is administrator-only by default.
router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_administrator)])


def service(conn: psycopg.Connection = Depends(get_conn, scope="function")) -> CatalogueService:
    return CatalogueService(conn)


@contextmanager
def writes(conn: psycopg.Connection, deleting: bool = False):
    """One savepoint for a write, and the HTTP answer for what the database or service refuses."""
    try:
        with conn.transaction():
            yield
    except NotFound as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
    except InUse as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None
    except TransitionError as error:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "%s. Change the status with PATCH /admin/requirements/{id}/status first." % error,
        ) from None
    except errors.UniqueViolation as error:
        rule = error.diag.constraint_name or "a unique rule"
        raise HTTPException(
            status.HTTP_409_CONFLICT, "A record with the same values already exists (%s)" % rule
        ) from None
    except errors.ForeignKeyViolation:
        if deleting:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Other records depend on this one (for example programmes, applications or "
                "verification history); remove or change them first",
            ) from None
        raise HTTPException(422, "A referenced record does not exist") from None
    except errors.CheckViolation as error:  # the models should have caught it first
        rule = error.diag.constraint_name or "a database rule"
        raise HTTPException(422, "The values break a rule (%s)" % rule) from None


def _sent(body) -> Dict[str, Any]:
    """The fields of a request that were actually sent."""
    return {name: getattr(body, name) for name in body.model_fields_set}


def _validated(model, values: Dict[str, Any]):
    """Validate a merged record with `model`; the 422 has the same shape as any other."""
    try:
        return model(**values)
    except ValidationError as error:
        raise RequestValidationError(error.errors()) from None


# --- universities ---------------------------------------------------------------------------------


@router.get("/universities", response_model=List[UniversityOut])
def list_universities(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    catalogue: CatalogueService = Depends(service),
) -> List[dict]:
    return catalogue.list_universities(limit, offset)


@router.post("/universities", response_model=UniversityOut, status_code=201)
def create_university(
    body: UniversityIn,
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    catalogue: CatalogueService = Depends(service),
) -> dict:
    with writes(conn):
        return catalogue.create_university(body.model_dump())


@router.get("/universities/{university_id}", response_model=UniversityOut)
def get_university(
    university_id: int,
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    catalogue: CatalogueService = Depends(service),
) -> dict:
    with writes(conn):
        return catalogue.get_university(university_id)


@router.patch("/universities/{university_id}", response_model=UniversityOut)
def update_university(
    university_id: int,
    body: UniversityPatch,
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    catalogue: CatalogueService = Depends(service),
) -> dict:
    with writes(conn):
        return catalogue.update_university(university_id, _sent(body))


@router.delete("/universities/{university_id}", status_code=204)
def delete_university(
    university_id: int,
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    catalogue: CatalogueService = Depends(service),
) -> Response:
    """409 while the university has programmes."""
    with writes(conn, deleting=True):
        catalogue.delete_university(university_id)
    return Response(status_code=204)


# --- sources --------------------------------------------------------------------------------------


@router.get("/sources", response_model=List[SourceOut])
def list_sources(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    catalogue: CatalogueService = Depends(service),
) -> List[dict]:
    return catalogue.list_sources(limit, offset)


@router.post("/sources", response_model=SourceOut, status_code=201)
def create_source(
    body: SourceIn,
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    catalogue: CatalogueService = Depends(service),
) -> dict:
    with writes(conn):
        return catalogue.create_source(body.model_dump())


@router.get("/sources/{source_id}", response_model=SourceOut)
def get_source(
    source_id: int,
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    catalogue: CatalogueService = Depends(service),
) -> dict:
    with writes(conn):
        return catalogue.get_source(source_id)


@router.patch("/sources/{source_id}", response_model=SourceOut)
def update_source(
    source_id: int,
    body: SourcePatch,
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    catalogue: CatalogueService = Depends(service),
) -> dict:
    """The URL and the tier can change only while no record, snapshot or passage uses the source."""
    with writes(conn):
        return catalogue.update_source(source_id, _sent(body))


@router.delete("/sources/{source_id}", status_code=204)
def delete_source(
    source_id: int,
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    catalogue: CatalogueService = Depends(service),
) -> Response:
    """409 while a requirement, deadline, snapshot or passage uses the source."""
    with writes(conn, deleting=True):
        catalogue.delete_source(source_id)
    return Response(status_code=204)


# --- programmes -----------------------------------------------------------------------------------


@router.get("/programmes", response_model=List[ProgrammeOut])
def list_programmes(
    university_id: Optional[int] = Query(None, gt=0),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    catalogue: CatalogueService = Depends(service),
) -> List[dict]:
    return catalogue.list_programmes(limit, offset, university_id)


@router.post("/programmes", response_model=ProgrammeOut, status_code=201)
def create_programme(
    body: ProgrammeIn,
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    catalogue: CatalogueService = Depends(service),
) -> dict:
    with writes(conn):
        return catalogue.create_programme(body.model_dump())


@router.get("/programmes/{programme_id}", response_model=ProgrammeDetail)
def get_programme(
    programme_id: int,
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    catalogue: CatalogueService = Depends(service),
) -> dict:
    """The programme with all its requirements and deadlines."""
    with writes(conn):
        return catalogue.programme_detail(programme_id)


@router.patch("/programmes/{programme_id}", response_model=ProgrammeOut)
def update_programme(
    programme_id: int,
    body: ProgrammePatch,
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    catalogue: CatalogueService = Depends(service),
) -> dict:
    with writes(conn):
        return catalogue.update_programme(programme_id, _sent(body))


@router.delete("/programmes/{programme_id}", status_code=204)
def delete_programme(
    programme_id: int,
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    catalogue: CatalogueService = Depends(service),
) -> Response:
    """Also deletes its requirements and deadlines. 409 if applications or a requirement's
    verification history refer to it."""
    with writes(conn, deleting=True):
        catalogue.delete_programme(programme_id)
    return Response(status_code=204)


# --- requirements ---------------------------------------------------------------------------------


@router.post(
    "/programmes/{programme_id}/requirements", response_model=RequirementOut, status_code=201
)
def create_requirement(
    programme_id: int,
    body: RequirementFields,
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    catalogue: CatalogueService = Depends(service),
) -> dict:
    """Unverified with a value, Missing without one. Verify it with the status endpoint."""
    with writes(conn):
        return catalogue.create_requirement(programme_id, body.model_dump())


@router.get("/requirements/{requirement_id}", response_model=RequirementOut)
def get_requirement(
    requirement_id: int,
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    catalogue: CatalogueService = Depends(service),
) -> dict:
    with writes(conn):
        return catalogue.get_requirement(requirement_id)


@router.patch("/requirements/{requirement_id}", response_model=RequirementOut)
def update_requirement(
    requirement_id: int,
    body: RequirementPatch,
    admin: User = Depends(require_administrator),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    catalogue: CatalogueService = Depends(service),
) -> dict:
    """Change a requirement. Editing what it says (value, operator, kind, test, section minimum,
    source) takes away its verification: it becomes Unverified (Missing if the value is removed)
    and the change is written to the verification log."""
    with writes(conn):
        current = catalogue.get_requirement(requirement_id)
        merged = {k: current[k] for k in RequirementFields.model_fields}
        merged.update(_sent(body))
        _validated(RequirementFields, merged)
        return catalogue.update_requirement(requirement_id, _sent(body), admin.id)


@router.delete("/requirements/{requirement_id}", status_code=204)
def delete_requirement(
    requirement_id: int,
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    catalogue: CatalogueService = Depends(service),
) -> Response:
    """409 once the requirement has verification history."""
    with writes(conn, deleting=True):
        catalogue.delete_requirement(requirement_id)
    return Response(status_code=204)


# --- deadlines ------------------------------------------------------------------------------------


@router.post("/programmes/{programme_id}/deadlines", response_model=DeadlineOut, status_code=201)
def create_deadline(
    programme_id: int,
    body: DeadlineFields,
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    catalogue: CatalogueService = Depends(service),
) -> dict:
    """Unverified with a date, Missing without one."""
    with writes(conn):
        return catalogue.create_deadline(programme_id, body.model_dump())


@router.get("/deadlines/{deadline_id}", response_model=DeadlineOut)
def get_deadline(
    deadline_id: int,
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    catalogue: CatalogueService = Depends(service),
) -> dict:
    with writes(conn):
        return catalogue.get_deadline(deadline_id)


@router.patch("/deadlines/{deadline_id}", response_model=DeadlineOut)
def update_deadline(
    deadline_id: int,
    body: DeadlinePatch,
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    catalogue: CatalogueService = Depends(service),
) -> dict:
    """Editing the date, operator, kind or source takes away its verification (not logged)."""
    with writes(conn):
        current = catalogue.get_deadline(deadline_id)
        merged = {k: current[k] for k in DeadlineFields.model_fields}
        merged.update(_sent(body))
        _validated(DeadlineFields, merged)
        return catalogue.update_deadline(deadline_id, _sent(body))


@router.delete("/deadlines/{deadline_id}", status_code=204)
def delete_deadline(
    deadline_id: int,
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    catalogue: CatalogueService = Depends(service),
) -> Response:
    with writes(conn, deleting=True):
        catalogue.delete_deadline(deadline_id)
    return Response(status_code=204)
