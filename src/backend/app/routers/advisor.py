"""The advisor (DIP-48): `POST /advisor/ask`, for applicants.

The question is mapped to a programme and requirement types, verified passages are retrieved, and
the language model answers from those passages alone, citing them. Every answered response lists
the cited passages with their source and verification date; when nothing verified supports an
answer, the response says so and points to the official page instead of guessing.
"""

import psycopg
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse

from app.db import get_conn
from app.dependencies import get_today
from app.llm import LLMClient, LLMConfigurationError, LLMError
from app.llm.config import get_llm_client
from app.repositories.users import User
from app.routers.profile import require_applicant
from app.schemas.advisor import AdvisorAnswer, AskRequest, LLMFailure
from app.services import advisor as service

router = APIRouter(prefix="/advisor", tags=["advisor"])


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


@router.post(
    "/ask",
    response_model=AdvisorAnswer,
    summary="Ask the advisor a question about a programme",
    responses={
        404: {"description": "The programme does not exist"},
        502: {"model": LLMFailure, "description": "The language model failed"},
        503: {"model": LLMFailure, "description": "The language model is not available"},
    },
)
def ask(
    body: AskRequest,
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn),
    llm: LLMClient = Depends(llm_client),
    today: date = Depends(get_today),
) -> AdvisorAnswer:
    """`status` is `answered` only when the answer cites verified passages; then `sources` lists
    each one with its source URL, tier and verification date, and `[C<id>]` marks in `answer`
    refer to `sources[].chunk_id`. Otherwise the response is a refusal with the official page."""
    try:
        return service.ask(conn, llm, user, body.question, body.programme_id, today)
    except service.ProgrammeNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Programme not found") from None
    except LLMError as error:
        code = 503 if error.retryable or error.code == "configuration" else 502
        return JSONResponse(status_code=code, content={"detail": _failure(error)})
