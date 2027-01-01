"""Onboarding (DIP-45): the language model proposes profile values from the applicant's own words;
the applicant answers follow-up questions and confirms. Applicants only.

- `GET /onboarding/draft`: the open draft, or the starting point before the first extraction.
- `POST /onboarding/extract`: read values from a text into the draft.
- `POST /onboarding/draft/confirm`: save the proposal (or a corrected version) as the profile.
- `DELETE /onboarding/draft`: discard the draft.

The draft is never used by matching; only the confirmed profile is.
"""

from datetime import date

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app import errors
from app.db import get_conn
from app.dependencies import get_today
from app.llm import LLMClient, LLMConfigurationError, LLMError
from app.llm.config import get_llm_client
from app.repositories.users import User
from app.routers.profile import require_applicant
from app.schemas.onboarding import ConfirmRequest, DraftOut, ExtractRequest, LLMFailure
from app.schemas.profile import ProfileOut
from app.services import onboarding as service

router = APIRouter(prefix="/onboarding", tags=["onboarding"])


def _failure(error: LLMError) -> dict:
    return LLMFailure(
        code=error.code, message=error.message, retryable=error.retryable
    ).model_dump()


def llm_client() -> LLMClient:
    """The configured client; 503 while the language model is not configured."""
    try:
        return get_llm_client()
    except LLMConfigurationError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, _failure(error)) from None


_NO_DRAFT = {404: {"description": "No open draft"}}


@router.get("/draft", response_model=DraftOut, summary="The onboarding draft")
def get_draft(
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
) -> DraftOut:
    """Before the first extraction (`status` "not_started") the proposal is the saved profile and
    `questions` already asks for what is missing."""
    return service.current(conn, user.id)


@router.post(
    "/extract",
    response_model=DraftOut,
    summary="Read profile values from the applicant's text",
    responses={
        429: {"description": "Too many extractions this hour"},
        502: {
            "model": LLMFailure,
            "description": "The language model failed or its answer could not be read",
        },
        503: {"model": LLMFailure, "description": "The language model is not available"},
    },
)
def extract(
    request: Request,
    body: ExtractRequest,
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    llm: LLMClient = Depends(llm_client),
) -> DraftOut:
    """Valid values go into the draft's `proposal`; values out of range or of the wrong kind are
    listed in `rejected` and change nothing. `questions` asks for required fields still missing.
    Nothing is saved to the profile until the applicant confirms."""
    try:
        return service.extract(conn, llm, user, body.text)
    except service.TooManyExtractions:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many extractions this hour; fill in the form or try later",
        ) from None
    except LLMError as error:
        # Returned, not raised, so the record of the failed call is committed.
        code = 503 if error.retryable or error.code == "configuration" else 502
        return errors.error_response(
            code, _failure(error), request_id=errors.request_id_of(request)
        )


@router.post(
    "/draft/confirm",
    response_model=ProfileOut,
    summary="Confirm the proposal as the profile",
    responses={
        **_NO_DRAFT,
        422: {"description": "Not confirmed, a value is invalid, or required fields are missing"},
    },
)
def confirm(
    body: ConfirmRequest,
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    today: date = Depends(get_today),
) -> ProfileOut:
    """Saves the proposal, or `profile` when the applicant corrected it, exactly like PUT
    /profile (eligibility and roadmaps are recomputed), and closes the draft."""
    try:
        return service.confirm(conn, user.id, body.profile, today)
    except service.NoDraft:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No open draft") from None
    except service.IncompleteProfile as error:
        raise HTTPException(
            422,
            {"message": str(error), "missing": error.missing},
        ) from None


@router.delete(
    "/draft",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Discard the draft",
    responses=_NO_DRAFT,
)
def discard(
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
) -> Response:
    try:
        service.discard(conn, user.id)
    except service.NoDraft:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No open draft") from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)
