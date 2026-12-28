"""Reminder settings of the applicant (DIP-65). Their JSON schema is the API contract."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ReminderSettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email_enabled: bool = Field(description="Send e-mail reminders at all")
    offsets_days: List[int] = Field(
        min_length=1,
        max_length=10,
        description="Days before a verified date to remind on; at least one, 0 to 365",
    )

    @field_validator("offsets_days")
    @classmethod
    def _days(cls, days: List[int]) -> List[int]:
        if any(d < 0 or d > 365 for d in days):
            raise ValueError("Each interval is 0 to 365 days")
        return sorted(set(days), reverse=True)


class ReminderSettingsOut(BaseModel):
    email_enabled: bool
    offsets_days: List[int] = Field(description="Largest first")
    saved: bool = Field(description="False while the applicant has not saved settings: defaults")
    updated_at: Optional[datetime] = None
