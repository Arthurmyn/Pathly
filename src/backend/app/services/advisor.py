"""Advisor answer generation (DIP-48).

question -> programme and requirement types -> verified retrieval (app/services/knowledge.py) ->
language model with the question and only the retrieved passages -> checked answer with sources.

The model never sees anything but the (redacted) question and the passages, and nothing it says is
shown unless it cites the passages (app/domain/advisor.py). When nothing verified is found the
model is not called at all. A refusal states no fact and points to the official page.
"""

from datetime import date
from typing import List, Optional

import psycopg

from app.domain import advisor as rules
from app.domain.redaction import redact
from app.llm import LLMClient, LLMRequest, Message
from app.repositories.users import User
from app.schemas.advisor import AdvisorAnswer, Scope, Source
from app.services import knowledge
from app.services.knowledge import Passage

PASSAGES = 5
ATTEMPTS = 2  # the first answer, and one more if it breaks the citation rules

REFUSAL = {
    "no_verified_sources": "I can't answer this from verified records: none of the programme "
    "data I hold on it is verified for this question today.",
    "not_answerable": "The verified records I found do not answer this question.",
    "uncited": "I could not produce an answer that is backed by the verified records.",
}


class ProgrammeNotFound(LookupError):
    """The given programme id does not exist."""


def _refusal(status: str, scope: Scope, official_url: Optional[str], call_id=None) -> AdvisorAnswer:
    where = (
        " Please check the official page: %s" % official_url
        if official_url
        else " Please check the official page of the programme."
    )
    return AdvisorAnswer(
        status=status,
        answer=REFUSAL[status] + where,
        sources=[],
        scope=scope,
        official_url=official_url,
        call_id=call_id,
    )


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


def ask(
    conn: psycopg.Connection,
    llm: LLMClient,
    user: User,
    question: str,
    programme_id: Optional[int],
    today: date,
) -> AdvisorAnswer:
    """Answer one question. Raises ProgrammeNotFound, or an LLMError from the model call."""
    question = redact(question, known=(user.email, user.email.split("@", 1)[0]))
    programme = _programme(conn, question, programme_id)
    types = rules.requirement_types(question)
    scope = Scope(
        programme_id=programme[0] if programme else None,
        programme_name=programme[1] if programme else None,
        requirement_types=list(types),
        widened=False,
    )
    official_url = programme[2] if programme else None

    query = rules.retrieval_query(question)
    passages: List[Passage] = []
    if query:
        scoped = programme[0] if programme else None
        passages = knowledge.search(
            conn, query, today, scoped, PASSAGES, record_kinds=types or None
        )
        if not passages and types:  # the mapping is a heuristic: try again without it
            passages = knowledge.search(conn, query, today, scoped, PASSAGES)
            scope.widened = bool(passages)
    if not passages:
        return _refusal("no_verified_sources", scope, official_url)

    by_id = {p.chunk_id: p for p in passages}
    system, message = rules.build_prompt(question, [(p.chunk_id, p.text) for p in passages])
    request = LLMRequest.ask(message, system=system, purpose="advisor")
    call_id = None
    for attempt in range(ATTEMPTS):
        response = llm.complete(request)
        call_id = response.call.call_id
        checked = rules.check_answer(response.text, by_id)
        if checked.declined:
            return _refusal("not_answerable", scope, official_url, call_id)
        if checked.ok and not response.truncated:
            return AdvisorAnswer(
                status="answered",
                answer=checked.text,
                sources=[_source(by_id[i]) for i in checked.cited],
                scope=scope,
                official_url=official_url,
                call_id=call_id,
            )
        problems = list(checked.problems) or ["the answer was cut off"]
        request = LLMRequest(
            messages=(
                *request.messages[:1],
                *_turn(response.text, rules.RETRY_NOTE % "; ".join(problems)),
            ),
            system=system,
            purpose="advisor",
        )
    return _refusal("uncited", scope, official_url, call_id)


def _turn(answer: str, note: str):
    return (Message("assistant", answer or "(empty)"), Message("user", note))
