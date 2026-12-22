"""Request and response models of onboarding profile extraction (DIP-45)."""

from datetime import datetime
from typing import Any, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.profile import ProfileIn

MAX_TEXT = 4000

_Strict = ConfigDict(extra="forbid")


class ExtractRequest(BaseModel):
    model_config = _Strict

    text: str = Field(
        min_length=1,
        max_length=MAX_TEXT,
        description="The applicant's own words. E-mails, phone and identity numbers and "
        "introduced names are removed before the text reaches the language model.",
    )


class ConfirmRequest(BaseModel):
    model_config = _Strict

    confirmed: Literal[True] = Field(description="Must be true: the applicant confirms")
    profile: Optional[ProfileIn] = Field(
        None, description="The profile as the applicant corrected it; the proposal if left out"
    )


class RejectedValue(BaseModel):
    field: str
    value: Any = None
    reason: str


class FollowUp(BaseModel):
    field: str
    question: str


class DraftOut(BaseModel):
    id: Optional[int] = Field(None, description="Null before the first extraction")
    status: Literal["not_started", "open"]
    proposal: ProfileIn = Field(description="Validated values; not used by matching")
    missing: List[str] = Field(description="Required fields that are still empty")
    questions: List[FollowUp] = Field(description="Follow-up questions for missing fields")
    rejected: List[RejectedValue] = Field(
        description="Values from the latest extraction that failed validation"
    )
    ready_to_confirm: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class LLMFailure(BaseModel):
    code: str
    message: str
    retryable: bool
