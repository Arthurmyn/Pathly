"""The advisor (DIP-48): `POST /advisor/ask`, for applicants.

The question is mapped to a programme and requirement types, verified passages are retrieved, and
the language model answers from those passages alone, citing them. Every answered response lists
the cited passages with their source and verification date; when nothing verified supports an
answer, the response says so and points to the official page instead of guessing.

Chat history (DIP-50): every answered or refused question is stored with its answer, refusal flag
and cited chunk ids; the applicant can list, read and delete conversations, and they are deleted
with the account.
"""

from datetime import date
from typing import List

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app import errors, ratelimit
from app.config import Settings, get_settings
from app.db import get_conn
from app.dependencies import get_today
from app.llm import LLMClient, LLMConfigurationError, LLMError
from app.llm.config import get_llm_client
from app.repositories.users import User
from app.routers.profile import require_applicant
from app.schemas.advisor import (
    AdvisorReply,
    AskRequest,
    ConversationOut,
    ConversationSummary,
    LLMFailure,
)
from app.services import advisor as service
from app.services import chat_history as history

router = APIRouter(prefix="/advisor", tags=["advisor"])


def limit_advisor(
    user: User = Depends(require_applicant), settings: Settings = Depends(get_settings)
) -> None:
    """At most `rate_limit_advisor_per_minute` questions per account per minute (429 after)."""
    ratelimit.enforce("advisor", str(user.id), settings.rate_limit_advisor_per_minute)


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
    response_model=AdvisorReply,
    summary="Ask the advisor a question about a programme",
    responses={
        404: {"description": "The programme or the conversation does not exist"},
        502: {"model": LLMFailure, "description": "The language model failed"},
        503: {"model": LLMFailure, "description": "The language model is not available"},
    },
)
def ask(
    request: Request,
    body: AskRequest,
    user: User = Depends(require_applicant),
    _limit: None = Depends(limit_advisor),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    llm: LLMClient = Depends(llm_client),
    today: date = Depends(get_today),
) -> AdvisorReply:
    """`status` is `answered` only when the answer cites verified passages; then `sources` lists
    each one with its source URL, tier and verification date, and `[C<id>]` marks in `answer`
    refer to `sources[].chunk_id`. Otherwise the response is a refusal with the official page.

    The question (redacted) and the answer, refusal or not, are stored in the conversation
    `conversation_id` (a new one when it is left out). A failed model call stores nothing."""
    try:
        if body.conversation_id is not None:
            history.check(conn, user.id, body.conversation_id)
        answer = service.ask(conn, llm, user, body.question, body.programme_id, today)
        stored = history.record(
            conn,
            user.id,
            body.conversation_id,
            service.redacted_question(user, body.question),
            answer,
        )
    except history.ConversationNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found") from None
    except service.ProgrammeNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Programme not found") from None
    except LLMError as error:
        code = 503 if error.retryable or error.code == "configuration" else 502
        return errors.error_response(
            code, _failure(error), request_id=errors.request_id_of(request)
        )
    return AdvisorReply(**answer.model_dump(), **stored)


_NO_CONVERSATION = {404: {"description": "The applicant has no conversation with this id"}}


@router.get(
    "/conversations",
    response_model=List[ConversationSummary],
    summary="The applicant's advisor conversations",
)
def list_conversations(
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
) -> List[ConversationSummary]:
    """Most recently used first, each titled with its first question."""
    return history.conversations(conn, user.id)


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationOut,
    summary="One conversation with its questions and answers",
    responses=_NO_CONVERSATION,
)
def get_conversation(
    conversation_id: int,
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
) -> ConversationOut:
    try:
        return history.conversation(conn, user.id, conversation_id)
    except history.ConversationNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found") from None


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Delete one conversation",
    responses=_NO_CONVERSATION,
)
def delete_conversation(
    conversation_id: int,
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
) -> Response:
    try:
        history.delete(conn, user.id, conversation_id)
    except history.ConversationNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found") from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/conversations",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Delete the whole advisor chat history",
)
def delete_history(
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
) -> Response:
    """Deletes every advisor conversation of the applicant; nothing to delete is not an error."""
    history.delete_all(conn, user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
