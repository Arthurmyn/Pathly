"""Response models of the roadmap endpoints (DIP-41). Their JSON schema is the API contract."""

from datetime import date
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class TaskOut(BaseModel):
    id: int
    key: Optional[str] = Field(None, description="Stable name of the task across versions")
    title: str
    reason: str
    type: Literal["action", "verify", "submit"]
    offset_days: int = Field(description="Days before the deadline the task is planned for")
    due_date: Optional[date] = Field(
        None, description="Null when the deadline is not verified: no date is invented"
    )
    date_status: Literal["dated", "to_verify"]
    asap: bool = Field(description="The planned date had passed, so the task is dated today")
    done: bool
    kept: bool = Field(
        description="Done earlier, and the current plan no longer asks for it. Kept in the list"
    )
    gap_requirement_id: Optional[int] = None
    depends_on: List[int] = Field(description="Ids of the tasks that come first")


class RoadmapOut(BaseModel):
    application_id: int
    roadmap_id: int
    version: int = Field(description="Starts at 1; a recomputation that changes the plan adds one")
    generated_on: date
    deadline_id: Optional[int] = Field(
        None, description="The verified deadline the dates count back from, if there is one"
    )
    deadline_date: Optional[date] = Field(None, description="The date of that deadline")
    total: int
    done: int
    tasks: List[TaskOut]


class TaskPatch(BaseModel):
    done: bool


class TaskChanged(BaseModel):
    task: TaskOut
    roadmap_id: int
    version: int = Field(description="The current version after the change was applied")
