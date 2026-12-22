"""Request and response models of the applications, shortlist and checklist endpoints (DIP-42).
Their JSON schema is the API contract."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

ApplicationStatus = Literal[
    "shortlisted", "preparing", "submitted", "accepted", "rejected", "withdrawn", "enrolled"
]

_Strict = ConfigDict(extra="forbid")


class ApplicationCreate(BaseModel):
    model_config = _Strict

    programme_id: int = Field(gt=0, description="The programme to add to the shortlist")


class StatusChange(BaseModel):
    model_config = _Strict

    status: ApplicationStatus


class ChecklistTick(BaseModel):
    model_config = _Strict

    done: bool


class ProgrammeSummary(BaseModel):
    id: int
    slug: str
    name: str
    level: Literal["bachelor", "master", "phd"]
    university: str
    country: str
    official_url: str


class ApplicationOut(BaseModel):
    id: int
    status: ApplicationStatus
    status_changed_at: datetime
    created_at: datetime
    next_statuses: List[ApplicationStatus] = Field(
        description="The statuses this application may change to now"
    )
    programme: ProgrammeSummary


class ChecklistItemOut(BaseModel):
    key: str = Field(description='"req-<requirement id>" or "doc-<name>"; use it to tick')
    kind: Literal["requirement", "document"]
    label: str
    detail: str = Field(description="The rule, or why the document is needed")
    requirement_id: Optional[int] = Field(None, description="Null for a standard document")
    requirement_kind: Optional[str] = None
    pathway: Optional[str] = None
    data_status: Optional[Literal["verified", "unverified", "stale", "missing", "conflict"]] = (
        Field(None, description="Status of the requirement's record today")
    )
    to_verify: bool = Field(
        description="The record is not Verified today: do not rely on it until it is confirmed"
    )
    verification: Optional[str] = None
    source_url: Optional[str] = None
    done: bool
    done_at: Optional[datetime] = None


class ChecklistOut(BaseModel):
    application_id: int
    programme_id: int
    pathway: Optional[str] = Field(None, description="The pathway filter, if one was given")
    total: int
    done: int
    items: List[ChecklistItemOut]
