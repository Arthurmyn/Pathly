"""Applicant profile API (DIP-36): request and response bodies, validated at the API boundary.

Ranges and scales are checked here, so an invalid value is a 422 and never reaches the rules:
- GPA: a value on one of the allowed scales, between 0 and the scale;
- IELTS: 0 to 9 in steps of 0.5 (overall and the four sections);
- TOEFL iBT: whole numbers, 0 to 120 overall and 0 to 30 per section;
- intake: "Spring", "Summer" or "Fall" and a year; budget: whole US dollars.
PUT replaces the whole profile: a field that is left out becomes empty.
"""

import re
from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

GPA_SCALES = (4, 4.3, 5, 10, 20, 100)
INTAKE = re.compile(r"^(Spring|Summer|Fall) (20[2-9][0-9])$")

_Strict = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class Gpa(BaseModel):
    model_config = _Strict

    value: float = Field(ge=0)
    scale: float = Field(description="One of %s" % ", ".join(str(s) for s in GPA_SCALES))

    @model_validator(mode="after")
    def _on_scale(self) -> "Gpa":
        if self.scale not in GPA_SCALES:
            raise ValueError("scale must be one of %s" % ", ".join(str(s) for s in GPA_SCALES))
        if self.value > self.scale:
            raise ValueError("value must not be above the scale")
        return self


class Sections(BaseModel):
    model_config = _Strict

    listening: Optional[float] = None
    reading: Optional[float] = None
    writing: Optional[float] = None
    speaking: Optional[float] = None


class LanguageTest(BaseModel):
    """A score, a plan to take the test, or both (for a retake)."""

    model_config = _Strict

    test: Literal["ielts", "toefl"]
    score: Optional[float] = None
    planned: bool = False
    sections: Optional[Sections] = None

    @model_validator(mode="after")
    def _in_range(self) -> "LanguageTest":
        if self.score is None and not self.planned:
            raise ValueError("give a score or set planned")
        if self.sections is not None and self.score is None:
            raise ValueError("section scores need an overall score")
        parts = self.sections.model_dump().values() if self.sections else []
        if self.test == "ielts":
            for value in [self.score, *parts]:
                if value is not None and not (0 <= value <= 9 and (value * 2).is_integer()):
                    raise ValueError("IELTS scores are 0 to 9 in steps of 0.5")
        else:
            if self.score is not None and not (0 <= self.score <= 120 and self.score.is_integer()):
                raise ValueError("TOEFL iBT scores are whole numbers from 0 to 120")
            for value in parts:
                if value is not None and not (0 <= value <= 30 and value.is_integer()):
                    raise ValueError("TOEFL iBT section scores are whole numbers from 0 to 30")
        return self


class Exam(BaseModel):
    model_config = _Strict

    name: str = Field(min_length=1, max_length=100)
    state: Literal["passed", "planned"]


class ProfileIn(BaseModel):
    """The whole profile. Every field may be left empty while onboarding is not finished."""

    model_config = _Strict

    current_degree: Optional[Literal["high_school", "bachelor", "master"]] = None
    target_level: Optional[Literal["bachelor", "master", "phd"]] = None
    field: Optional[str] = Field(None, min_length=1, max_length=200)
    target_countries: List[str] = Field(default_factory=list, max_length=20)
    gpa: Optional[Gpa] = None
    language_tests: List[LanguageTest] = Field(default_factory=list, max_length=2)
    exams: List[Exam] = Field(default_factory=list, max_length=20)
    work_years: Optional[float] = Field(None, ge=0, le=60)
    work_field: Optional[Literal["same", "related", "other"]] = None
    funding: Optional[Literal["self", "scholarship", "unsure"]] = None
    documents_ready: Optional[bool] = None
    intake: Optional[str] = Field(None, examples=["Fall 2027"])
    budget_usd: Optional[int] = Field(None, ge=0, le=10_000_000)

    @field_validator("target_countries")
    @classmethod
    def _countries(cls, values: List[str]) -> List[str]:
        result: List[str] = []
        for value in values:
            value = value.strip()
            if not 2 <= len(value) <= 100:
                raise ValueError("a country name has 2 to 100 characters")
            if value.lower() not in (v.lower() for v in result):
                result.append(value)
        return result

    @field_validator("language_tests")
    @classmethod
    def _one_entry_per_test(cls, values: List[LanguageTest]) -> List[LanguageTest]:
        if len({v.test for v in values}) != len(values):
            raise ValueError("each language test may appear once")
        return values

    @field_validator("exams")
    @classmethod
    def _one_entry_per_exam(cls, values: List[Exam]) -> List[Exam]:
        if len({v.name.lower() for v in values}) != len(values):
            raise ValueError("each exam may appear once")
        return values

    @field_validator("intake")
    @classmethod
    def _intake(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and not INTAKE.match(value):
            raise ValueError('intake is "Spring", "Summer" or "Fall" and a year, e.g. "Fall 2027"')
        return value

    @field_validator("work_years")
    @classmethod
    def _tenths(cls, value: Optional[float]) -> Optional[float]:
        if value is not None and round(value, 1) != value:
            raise ValueError("work_years has at most one decimal place")
        return value


class ProfileOut(ProfileIn):
    """The stored profile. `updated_at` is null when the applicant has not saved one yet."""

    model_config = ConfigDict(extra="forbid")

    updated_at: Optional[datetime] = None


def language_json(tests: List[LanguageTest]) -> Dict[str, dict]:
    """The `language_tests` column: {"ielts": {"score": ..., "planned": ..., "sections": ...}}."""
    return {
        t.test: {
            "score": t.score,
            "planned": t.planned,
            "sections": t.sections.model_dump() if t.sections else None,
        }
        for t in tests
    }
