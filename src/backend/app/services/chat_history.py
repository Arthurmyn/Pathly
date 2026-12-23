"""Advisor chat history (DIP-50): conversations and messages of one applicant.

Each answered or refused question is stored as two messages in one transaction: the question (as
it was sent to the model, after redaction) and the answer with its status, refusal flag, cited
chunk ids, programme and model call id. A failed model call stores nothing. Every function takes
the signed-in user's id; another user's conversation is "not found". Conversations and messages
go with the account (ON DELETE CASCADE) and can be deleted by the applicant at any time.
"""

from typing import List, Optional

import psycopg

from app.schemas.advisor import (
    AdvisorAnswer,
    ConversationOut,
    ConversationSummary,
    MessageOut,
)

KIND = "advisor"
TITLE_LENGTH = 80
EMPTY_QUESTION = "[removed]"  # nothing left after redaction


class ConversationNotFound(LookupError):
    """No advisor conversation with this id for this applicant."""


def check(conn: psycopg.Connection, user_id: int, conversation_id: int) -> None:
    """Raise ConversationNotFound unless the conversation is the applicant's advisor chat."""
    row = conn.execute(
        "SELECT 1 FROM conversations WHERE id = %s AND user_id = %s AND kind = %s",
        (conversation_id, user_id, KIND),
    ).fetchone()
    if row is None:
        raise ConversationNotFound(conversation_id)


def record(
    conn: psycopg.Connection,
    user_id: int,
    conversation_id: Optional[int],
    question: str,
    answer: AdvisorAnswer,
) -> dict:
    """Store the question and the answer; a new conversation when `conversation_id` is None.
    Returns the ids: conversation_id, question_id, answer_id."""
    with conn.transaction():
        if conversation_id is None:
            conversation_id = conn.execute(
                "INSERT INTO conversations (user_id, kind) VALUES (%s, %s) RETURNING id",
                (user_id, KIND),
            ).fetchone()["id"]
        else:
            locked = conn.execute(
                "UPDATE conversations SET updated_at = now() "
                "WHERE id = %s AND user_id = %s AND kind = %s RETURNING id",
                (conversation_id, user_id, KIND),
            ).fetchone()
            if locked is None:  # deleted while the model was answering
                raise ConversationNotFound(conversation_id)
        question_id = conn.execute(
            "INSERT INTO messages (conversation_id, author, body, programme_id) "
            "VALUES (%s, 'user', %s, %s) RETURNING id",
            (conversation_id, question.strip() or EMPTY_QUESTION, answer.scope.programme_id),
        ).fetchone()["id"]
        answer_id = conn.execute(
            "INSERT INTO messages (conversation_id, author, body, status, refused, "
            "cited_chunk_ids, programme_id, call_id) "
            "VALUES (%s, 'assistant', %s, %s, %s, %s, %s, %s) RETURNING id",
            (
                conversation_id,
                answer.answer,
                answer.status,
                answer.status != "answered",
                [s.chunk_id for s in answer.sources],
                answer.scope.programme_id,
                answer.call_id,
            ),
        ).fetchone()["id"]
    return {"conversation_id": conversation_id, "question_id": question_id, "answer_id": answer_id}


def conversations(conn: psycopg.Connection, user_id: int) -> List[ConversationSummary]:
    """The applicant's advisor conversations, most recently used first."""
    rows = conn.execute(
        "SELECT c.id, c.started_at, c.updated_at, count(m.id) AS messages, "
        "(SELECT body FROM messages q WHERE q.conversation_id = c.id AND q.author = 'user' "
        " ORDER BY q.id LIMIT 1) AS first_question "
        "FROM conversations c LEFT JOIN messages m ON m.conversation_id = c.id "
        "WHERE c.user_id = %s AND c.kind = %s "
        "GROUP BY c.id ORDER BY c.updated_at DESC, c.id DESC",
        (user_id, KIND),
    ).fetchall()
    return [
        ConversationSummary(
            id=r["id"],
            title=_title(r["first_question"]),
            started_at=r["started_at"],
            updated_at=r["updated_at"],
            messages=r["messages"],
        )
        for r in rows
    ]


def _title(question: Optional[str]) -> str:
    if not question:
        return ""
    return question if len(question) <= TITLE_LENGTH else question[: TITLE_LENGTH - 1] + "…"


def conversation(conn: psycopg.Connection, user_id: int, conversation_id: int) -> ConversationOut:
    row = conn.execute(
        "SELECT id, started_at, updated_at FROM conversations "
        "WHERE id = %s AND user_id = %s AND kind = %s",
        (conversation_id, user_id, KIND),
    ).fetchone()
    if row is None:
        raise ConversationNotFound(conversation_id)
    messages = conn.execute(
        "SELECT id, author, body, status, refused, cited_chunk_ids, programme_id, at "
        "FROM messages WHERE conversation_id = %s ORDER BY id",
        (conversation_id,),
    ).fetchall()
    return ConversationOut(
        id=row["id"],
        started_at=row["started_at"],
        updated_at=row["updated_at"],
        messages=[MessageOut(**m) for m in messages],
    )


def delete(conn: psycopg.Connection, user_id: int, conversation_id: int) -> None:
    gone = conn.execute(
        "DELETE FROM conversations WHERE id = %s AND user_id = %s AND kind = %s RETURNING id",
        (conversation_id, user_id, KIND),
    ).fetchone()
    if gone is None:
        raise ConversationNotFound(conversation_id)


def delete_all(conn: psycopg.Connection, user_id: int) -> int:
    """Delete every advisor conversation of the applicant; the number deleted."""
    rows = conn.execute(
        "DELETE FROM conversations WHERE user_id = %s AND kind = %s RETURNING id",
        (user_id, KIND),
    ).fetchall()
    return len(rows)
