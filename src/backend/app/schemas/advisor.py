"""Request and response models of the advisor (DIP-48). Their JSON schema is the API contract."""

from datetime import date, datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.domain.advisor import MAX_QUESTION


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(
        min_length=1,
        max_length=MAX_QUESTION,
        description="The applicant's question. E-mails, phone and identity numbers and "
        "introduced names are removed before it reaches the language model.",
    )
    programme_id: Optional[int] = Field(
        None,
        ge=1,
        description="Ask about this programme. Without it, the programme is taken from the "
        "question if it names exactly one.",
    )
    conversation_id: Optional[int] = Field(
        None,
        ge=1,
        description="Continue this conversation of the applicant (DIP-50); a new one when left "
        "out. Earlier messages are stored, not sent to the model: each question is answered "
        "on its own.",
    )


class Source(BaseModel):
    """A passage the answer cites, with where it comes from and when it was verified."""

    chunk_id: int = Field(description="The identifier used in the answer, as [C<chunk_id>]")
    text: str
    kind: Literal["requirement", "deadline"]
    record_kind: str = Field(description="The requirement kind (for example gpa_min) or deadline")
    programme_id: int
    source_url: str
    source_title: str
    source_tier: int
    verified_at: date
    valid_until: Optional[date] = Field(None, description="The last day the record is valid")


class Scope(BaseModel):
    """How the question was mapped before retrieval."""

    programme_id: Optional[int] = None
    programme_name: Optional[str] = None
    requirement_types: List[str] = Field(
        description="Record kinds the question was mapped to; empty when none was recognised"
    )
    widened: bool = Field(
        description="Nothing matched the requirement types, so the search was widened to all"
    )


class RecordNotice(BaseModel):
    """A record of the programme that is Stale or in Conflict, so it was not used."""

    kind: Literal["requirement", "deadline"]
    record_kind: str
    label: str
    status: Literal["stale", "conflict"]
    verified_at: Optional[date] = None
    valid_until: Optional[date] = Field(None, description="The last day it was valid")
    conflict_note: Optional[str] = None
    source_url: str
    source_title: str


class AdvisorAnswer(BaseModel):
    status: Literal[
        "answered",
        "off_topic",
        "programme_not_in_catalogue",
        "no_verified_sources",
        "record_stale",
        "record_conflict",
        "not_answerable",
        "invalid_citation",
        "unsupported_figure",
        "incomplete_answer",
    ] = Field(
        description="answered: `answer` is grounded and `sources` lists what it cites. "
        "Anything else is a refusal with that reason: nothing is claimed, and `answer` is a "
        "fixed text (for record_stale and record_conflict it states the record's status)."
    )
    answer: str = Field(
        description="Every statement ends with [C<chunk_id>] naming a source. For a refusal, "
        "a fixed text that points to the official page"
    )
    sources: List[Source] = Field(
        description="The cited passages, in order of first citation; never empty when answered"
    )
    scope: Scope
    notices: List[RecordNotice] = Field(
        description="Stale or Conflict records of the programme (of the kinds asked about) that "
        "were not used; stated in the refusal text, and listed here also beside an answer"
    )
    official_url: Optional[str] = Field(
        None, description="The programme's official page, when the programme is known"
    )
    call_id: Optional[str] = Field(None, description="Id of the language model call, if any")


class AdvisorReply(AdvisorAnswer):
    """The answer with where it was stored in the chat history (DIP-50)."""

    conversation_id: int
    question_id: int = Field(description="The stored question message")
    answer_id: int = Field(description="The stored answer message")


class MessageOut(BaseModel):
    id: int
    author: Literal["user", "assistant"]
    body: str = Field(description="The question as sent to the model (redacted), or the answer")
    status: Optional[str] = Field(
        None, description="For an answer: answered, or the refusal reason"
    )
    refused: bool
    cited_chunk_ids: List[int] = Field(description="Knowledge chunks the answer cites")
    programme_id: Optional[int] = None
    at: datetime


class ConversationSummary(BaseModel):
    id: int
    title: str = Field(description="The first question, shortened")
    started_at: datetime
    updated_at: datetime
    messages: int


class ConversationOut(BaseModel):
    id: int
    started_at: datetime
    updated_at: datetime
    messages: List[MessageOut]


class LLMFailure(BaseModel):
    code: str
    message: str
    retryable: bool
