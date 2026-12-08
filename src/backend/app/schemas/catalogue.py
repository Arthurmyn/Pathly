"""Request and response models for the administrator's catalogue API (DIP-34).

The limits repeat the database constraints (see db/migrations), so a bad value is refused with a
422 that names the field instead of reaching the database. The database still has the last word.
Request models refuse unknown fields: a client cannot send a `status` or an `id` and have it
ignored without noticing.
"""

import math
from datetime import date
from typing import Annotated, Any, ClassVar, FrozenSet, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Url = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=2048, pattern=r"^https?://\S+$")
]
Slug = Annotated[str, StringConstraints(max_length=120, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]

Level = Literal["bachelor", "master", "phd"]
Format = Literal["on_campus", "online", "hybrid"]
RequirementKind = Literal[
    "degree_required",
    "gpa_min",
    "language_min",
    "exam_required",
    "work_experience_min",
    "documents_ready",
]
RequirementOperator = Literal["gte", "lte", "eq", "in"]
DeadlineKind = Literal["application", "scholarship", "documents", "other"]
DeadlineOperator = Literal["lte", "gte", "eq"]
LanguageTest = Literal["ielts", "toefl"]
DataStatusName = Literal["verified", "unverified", "stale", "missing", "conflict"]


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Patch(_Request):
    """A partial update: only the fields that are sent change; `null` clears a nullable one."""

    nullable: ClassVar[FrozenSet[str]] = frozenset()

    @model_validator(mode="after")
    def _something_is_sent_and_required_fields_are_not_null(self):
        if not self.model_fields_set:
            raise ValueError("Send at least one field to change")
        for name in self.model_fields_set:
            if getattr(self, name) is None and name not in self.nullable:
                raise ValueError("%s cannot be null" % name)
        return self


# --- universities and sources ---------------------------------------------------------------------


class UniversityIn(_Request):
    name: Text
    country: Text
    website_url: Optional[Url] = None


class UniversityPatch(_Patch):
    nullable = frozenset({"website_url"})
    name: Optional[Text] = None
    country: Optional[Text] = None
    website_url: Optional[Url] = None


class UniversityOut(BaseModel):
    id: int
    name: str
    country: str
    website_url: Optional[str] = None


class SourceIn(_Request):
    url: Url
    title: Text
    tier: int = Field(ge=1, le=3)


class SourcePatch(_Patch):
    url: Optional[Url] = None
    title: Optional[Text] = None
    tier: Optional[int] = Field(None, ge=1, le=3)


class SourceOut(BaseModel):
    id: int
    url: str
    title: str
    tier: int


# --- programmes -----------------------------------------------------------------------------------


class ProgrammeIn(_Request):
    university_id: int = Field(gt=0)
    slug: Slug
    name: Text
    level: Level
    field: Text
    language: Text
    format: Format
    official_url: Url


class ProgrammePatch(_Patch):
    university_id: Optional[int] = Field(None, gt=0)
    slug: Optional[Slug] = None
    name: Optional[Text] = None
    level: Optional[Level] = None
    field: Optional[Text] = None
    language: Optional[Text] = None
    format: Optional[Format] = None
    official_url: Optional[Url] = None


class ProgrammeOut(BaseModel):
    id: int
    university_id: int
    slug: str
    name: str
    level: str
    field: str
    language: str
    format: str
    official_url: str


# --- requirements ---------------------------------------------------------------------------------


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def check_requirement_value(kind: str, operator: str, value: Any) -> None:
    """Raise ValueError unless `value` fits the operator and the kind (None means no value yet)."""
    if value is None:
        return
    if operator in ("gte", "lte"):
        if not _is_number(value):
            raise ValueError("value must be a number for gte and lte")
        if value < 0:
            raise ValueError("value must not be negative")
        if kind == "gpa_min" and value > 4:
            raise ValueError("a GPA threshold is between 0 and 4")
    elif operator == "in":
        ok = isinstance(value, list) and value
        if not ok or not all(isinstance(v, str) and v.strip() or _is_number(v) for v in value):
            raise ValueError("value must be a non-empty list of strings or numbers for in")
    elif not (isinstance(value, (str, bool)) or _is_number(value)):
        raise ValueError("value must be one string, number or boolean for eq")
    if isinstance(value, str) and not value.strip():
        raise ValueError("value must not be blank")


class RequirementFields(_Request):
    """The content of a requirement. Its status is not a field: see CatalogueRecords."""

    source_id: int = Field(gt=0)
    kind: RequirementKind
    label: Text
    operator: RequirementOperator
    # Leave it out (or null) while the programme's value is not known: the record is then Missing.
    value: Any = None
    test: Optional[LanguageTest] = None
    # IELTS only: the minimum for each section, one decimal (0 to 9).
    section_min: Optional[float] = Field(None, ge=0, le=9)
    unit: Optional[Text] = None
    pathway: Text

    @model_validator(mode="after")
    def _consistent(self):
        check_requirement_value(self.kind, self.operator, self.value)
        if self.kind == "language_min" and self.test is None:
            raise ValueError("A language requirement names its test (ielts or toefl)")
        if self.section_min is not None:
            if self.test != "ielts":
                raise ValueError("section_min is only for IELTS")
            if round(self.section_min, 1) != self.section_min:
                raise ValueError("section_min has at most one decimal")
        return self


class RequirementPatch(_Patch):
    nullable = frozenset({"value", "test", "section_min", "unit"})
    source_id: Optional[int] = Field(None, gt=0)
    kind: Optional[RequirementKind] = None
    label: Optional[Text] = None
    operator: Optional[RequirementOperator] = None
    value: Any = None
    test: Optional[LanguageTest] = None
    section_min: Optional[float] = Field(None, ge=0, le=9)
    unit: Optional[Text] = None
    pathway: Optional[Text] = None


class RequirementOut(BaseModel):
    id: int
    programme_id: int
    source_id: int
    kind: str
    label: str
    operator: str
    value: Any = None
    test: Optional[str] = None
    section_min: Optional[float] = None
    unit: Optional[str] = None
    pathway: str
    status: DataStatusName
    verified_at: Optional[date] = None
    valid_until: Optional[date] = None
    conflict_note: Optional[str] = None


# --- deadlines ------------------------------------------------------------------------------------


class DeadlineFields(_Request):
    source_id: int = Field(gt=0)
    kind: DeadlineKind
    label: Text
    operator: DeadlineOperator
    # Leave it out (or null) while the date is not known: the record is then Missing.
    due_date: Optional[date] = None
    pathway: Text


class DeadlinePatch(_Patch):
    nullable = frozenset({"due_date"})
    source_id: Optional[int] = Field(None, gt=0)
    kind: Optional[DeadlineKind] = None
    label: Optional[Text] = None
    operator: Optional[DeadlineOperator] = None
    due_date: Optional[date] = None
    pathway: Optional[Text] = None


class DeadlineOut(BaseModel):
    id: int
    programme_id: int
    source_id: int
    kind: str
    label: str
    operator: str
    due_date: Optional[date] = None
    pathway: str
    status: DataStatusName
    verified_at: Optional[date] = None
    valid_until: Optional[date] = None
    conflict_note: Optional[str] = None


class ProgrammeDetail(ProgrammeOut):
    """A programme with everything entered for it."""

    requirements: List[RequirementOut]
    deadlines: List[DeadlineOut]
