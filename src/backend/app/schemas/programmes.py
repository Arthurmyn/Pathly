"""Response models of the programme catalogue (DIP-35). Their JSON schema is the API contract."""

from datetime import date
from typing import Any, List, Literal, Optional

from pydantic import BaseModel, Field

DataStatusName = Literal["verified", "unverified", "stale", "missing", "conflict"]


class UniversityView(BaseModel):
    id: int
    name: str
    country: str
    website_url: Optional[str] = None


class SourceView(BaseModel):
    url: str
    title: str
    tier: int = Field(description="1 is an official source; only Tier 1 can make a record Verified")


class DeadlineView(BaseModel):
    id: int
    kind: str
    label: str
    operator: str
    due_date: Optional[date] = None
    pathway: str
    status: DataStatusName
    verified_at: Optional[date] = None
    valid_until: Optional[date] = None
    conflict_note: Optional[str] = None
    source: SourceView


class ProgrammeSummary(BaseModel):
    id: int
    slug: str
    name: str
    level: Literal["bachelor", "master", "phd"]
    field: str
    language: str
    format: Literal["on_campus", "online", "hybrid"]
    official_url: str
    university: UniversityView
    requirements_total: int
    requirements_verified: int = Field(
        description="Requirements that are Verified today (inside their validity window)"
    )
    application_deadline: Optional["DeadlineView"] = Field(
        None,
        description="The programme's application deadline with its status today, if it has one",
    )


class ProgrammeList(BaseModel):
    total: int = Field(description="Programmes that match the filters, before limit and offset")
    limit: int
    offset: int
    items: List[ProgrammeSummary]


class RequirementView(BaseModel):
    id: int
    kind: str
    label: str
    operator: str
    value: Any = None
    test: Optional[str] = None
    section_min: Optional[float] = None
    unit: Optional[str] = None
    pathway: str
    status: DataStatusName = Field(
        description="The status today: a Verified record past valid_until is already Stale, "
        "and one without a Tier 1 source is Unverified"
    )
    verified_at: Optional[date] = None
    valid_until: Optional[date] = None
    conflict_note: Optional[str] = None
    source: SourceView


class ProgrammeWithRequirements(ProgrammeSummary):
    requirements: List[RequirementView]
    deadlines: List[DeadlineView]
