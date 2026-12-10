"""Response models of the eligibility report (DIP-39). Their JSON schema is the API contract."""

from datetime import date
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

Outcome = Literal["met", "not_met", "pending", "unknown"]
DataStatusName = Literal["verified", "unverified", "stale", "missing", "conflict"]
Reason = Literal[
    "requirement_not_met",
    "planned_not_taken",
    "profile_value_missing",
    "cannot_compare",
    "record_conflict",
    "record_stale",
    "record_unverified",
    "record_missing",
]


class SourceRef(BaseModel):
    url: str
    title: str
    tier: int


class Verification(BaseModel):
    status: DataStatusName = Field(description="The record's status on the evaluation day")
    verified_at: Optional[date] = None
    valid_until: Optional[date] = None
    text: str = Field(description="Always present: when it was verified, or why it is not")


class RequirementResult(BaseModel):
    requirement_id: int
    kind: str
    label: str
    pathway: str
    outcome: Outcome = Field(
        description="met, not_met, pending (a planned test or exam) or unknown. "
        "Unknown is never reported as met."
    )
    rule: str = Field(description="What the requirement asks, in words. Always present")
    applicant_value: str = Field(
        description="What the profile says about it, or that it is not in the profile"
    )
    profile_has_value: bool
    explanation: str
    source: SourceRef
    verification: Verification
    gap_reason: Optional[Reason] = Field(None, description="Why it is a gap; null when met")
    required: Any = Field(None, description="The required value as stored; null while missing")
    compared_value: Any = Field(
        None, description="The applicant value after conversion, if it was compared"
    )
    normalisation: Optional[str] = Field(None, description="How the value was converted, if so")


class GapItem(BaseModel):
    requirement_id: int
    label: str


class Gap(BaseModel):
    reason: Reason
    title: str
    action: str
    outcome_counts: Dict[str, int]
    requirements: List[GapItem]


class Summary(BaseModel):
    total: int
    met: int
    not_met: int
    pending: int
    unknown: int
    all_met: bool = Field(
        description="True only when there is at least one requirement and all are met"
    )
    gaps: List[Gap] = Field(description="Requirements that are not met, grouped by reason")


class ProgrammeRef(BaseModel):
    id: int
    slug: str
    name: str


class EligibilityReport(BaseModel):
    application_id: int
    programme: ProgrammeRef
    evaluated_on: date
    profile_saved: bool = Field(description="False when the applicant has not saved a profile yet")
    summary: Summary
    results: List[RequirementResult]
