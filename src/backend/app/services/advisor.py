"""Advisor answer generation (DIP-48) with the guardrails of DIP-49.

question -> topic and catalogue checks -> programme and requirement types -> verified retrieval
(app/services/knowledge.py) -> language model with the question and only the retrieved passages ->
validated answer with sources.

Every way out that is not a validated answer is a refusal with one reason
(app/domain/guardrails.py):
off topic, a programme outside the catalogue, nothing verified, a Stale or Conflict record (whose
status is stated), the model's NO_ANSWER, an invalid citation, a number or date the cited passage
does not state, or a cut-off answer. The model is called only when verified passages exist, sees
only the redacted question and those passages, and nothing it wrote is shown with a refusal.
"""

from datetime import date
from typing import List, Optional

import psycopg

from app.domain import advisor as rules
from app.domain import guardrails as guard
from app.domain.redaction import redact
from app.llm import LLMClient, LLMRequest, Message
from app.repositories.users import User
from app.schemas.advisor import AdvisorAnswer, RecordNotice, Scope, Source
from app.services import knowledge
from app.services.knowledge import Passage

PASSAGES = 5
ATTEMPTS = 2  # the first answer, and one more if it breaks the rules


class ProgrammeNotFound(LookupError):
    """The given programme id does not exist."""


def _refusal(
    reason: str,
    scope: Scope,
    official_url: Optional[str],
    call_id: Optional[str] = None,
    notices: List[guard.Notice] = (),
    names: List[str] = (),
) -> AdvisorAnswer:
    return AdvisorAnswer(
        status=reason,
        answer=guard.refusal_text(reason, official_url, notices, names),
        sources=[],
        scope=scope,
        notices=[_notice(n) for n in notices],
        official_url=official_url,
        call_id=call_id,
    )


def _notice(n: guard.Notice) -> RecordNotice:
    return RecordNotice(**vars(n))


def _source(p: Passage) -> Source:
    return Source(
        chunk_id=p.chunk_id,
        text=p.text,
        kind=p.kind,
        record_kind=p.record_kind,
        programme_id=p.programme_id,
        source_url=p.source_url,
        source_title=p.source_title,
        source_tier=p.source_tier,
        verified_at=p.verified_at,
        valid_until=p.valid_until,
    )


def _programme(conn: psycopg.Connection, question: str, programme_id: Optional[int]):
    """(id, name, official_url) of the programme the question is about, or None."""
    if programme_id is not None:
        row = conn.execute(
            "SELECT id, name, official_url FROM programmes WHERE id = %s", (programme_id,)
        ).fetchone()
        if row is None:
            raise ProgrammeNotFound(programme_id)
    else:
        rows = conn.execute("SELECT id, name, slug, official_url FROM programmes").fetchall()
        found = rules.match_programme(question, [(r["id"], r["name"], r["slug"]) for r in rows])
        row = next((r for r in rows if r["id"] == found), None)
    return (row["id"], row["name"], row["official_url"]) if row else None


def _unknown_names(conn: psycopg.Connection, question: str) -> List[str]:
    rows = conn.execute(
        "SELECT p.name, p.slug, p.field, p.level, u.name AS university FROM programmes p "
        "JOIN universities u ON u.id = p.university_id"
    ).fetchall()
    return guard.outside_catalogue(
        question, [(r["name"], r["slug"], r["field"], r["university"], r["level"]) for r in rows]
    )


def redacted_question(user: User, question: str) -> str:
    """The question as the model sees it and as the chat history stores it."""
    return redact(question, known=(user.email, user.email.split("@", 1)[0]))


def ask(
    conn: psycopg.Connection,
    llm: LLMClient,
    user: User,
    question: str,
    programme_id: Optional[int],
    today: date,
) -> AdvisorAnswer:
    """Answer one question. Raises ProgrammeNotFound, or an LLMError from the model call."""
    question = redacted_question(user, question)
    programme = _programme(conn, question, programme_id)
    types = rules.requirement_types(question)
    scope = Scope(
        programme_id=programme[0] if programme else None,
        programme_name=programme[1] if programme else None,
        requirement_types=list(types),
        widened=False,
    )
    official_url = programme[2] if programme else None

    # Guardrails before anything is retrieved or sent.
    if not guard.is_admission_topic(question):
        return _refusal(guard.OFF_TOPIC, scope, official_url)
    if programme_id is None:  # an explicit id is a catalogue programme by definition
        unknown = _unknown_names(conn, question)
        if unknown:
            return _refusal(guard.PROGRAMME_NOT_IN_CATALOGUE, scope, None, names=unknown)

    query = rules.retrieval_query(question)
    scoped = programme[0] if programme else None
    notices = knowledge.unusable_records(conn, today, scoped, types) if programme else []
    passages: List[Passage] = []
    if query:
        passages = knowledge.search(
            conn, query, today, scoped, PASSAGES, record_kinds=types or None
        )
        if not passages and types:
            if notices:  # the asked-about record is Stale or in Conflict: say so, do not widen
                return _refusal(
                    guard.refusal_reason_for(notices), scope, official_url, None, notices
                )
            passages = knowledge.search(conn, query, today, scoped, PASSAGES)
            scope.widened = bool(passages)
        passages = rules.narrow_to_named_tests(question, passages)
    if not passages:
        reason = guard.refusal_reason_for(notices)
        return _refusal(reason, scope, official_url, None, notices)

    by_id = {p.chunk_id: p for p in passages}
    texts = {p.chunk_id: p.text for p in passages}
    system, message = rules.build_prompt(question, [(p.chunk_id, p.text) for p in passages])
    request = LLMRequest.ask(message, system=system, purpose="advisor")
    call_id = None
    verdict = None
    for _ in range(ATTEMPTS):
        response = llm.complete(request)
        call_id = response.call.call_id
        verdict = guard.validate_answer(response.text, texts, truncated=response.truncated)
        if verdict.ok:
            return AdvisorAnswer(
                status="answered",
                answer=verdict.text,
                sources=[_source(by_id[i]) for i in verdict.cited],
                scope=scope,
                notices=[_notice(n) for n in notices],
                official_url=official_url,
                call_id=call_id,
            )
        if verdict.reason == guard.NOT_ANSWERABLE:
            break
        request = LLMRequest(
            messages=(
                *request.messages[:1],
                Message("assistant", response.text or "(empty)"),
                Message("user", rules.RETRY_NOTE % "; ".join(verdict.problems)),
            ),
            system=system,
            purpose="advisor",
        )
    return _refusal(verdict.reason, scope, official_url, call_id, notices)
