"""Roadmap of an application and its tasks (DIP-41).

GET /applications/{id}/roadmap returns the current version; PATCH /roadmap/tasks/{id} marks one
task done or not done. Both belong to the signed-in applicant: another applicant's data is a 404.
"""

from datetime import date

import psycopg
from fastapi import APIRouter, Depends, HTTPException, status

from app.db import get_conn
from app.dependencies import get_today
from app.repositories.users import User
from app.routers.profile import require_applicant
from app.schemas.roadmap import RoadmapOut, TaskChanged, TaskPatch
from app.services import roadmaps

router = APIRouter(tags=["roadmap"])


@router.get(
    "/applications/{application_id}/roadmap",
    response_model=RoadmapOut,
    summary="The current roadmap of an application",
    responses={404: {"description": "The applicant has no application with this id"}},
)
def get_roadmap(
    application_id: int,
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    today: date = Depends(get_today),
) -> RoadmapOut:
    """The tasks in order, each with its date (or `to_verify` when the deadline is not verified),
    its reason and what it waits for. The roadmap is created on the first read and then follows
    the profile, the tasks and the status of the programme's requirements: when one of them
    changes the plan, a new version is made, and tasks already done stay done."""
    roadmap = roadmaps.get_roadmap(conn, user.id, application_id, today)
    if roadmap is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    return roadmap


@router.patch(
    "/roadmap/tasks/{task_id}",
    response_model=TaskChanged,
    summary="Mark a roadmap task done or not done",
    responses={
        404: {"description": "The applicant has no task with this id"},
        409: {"description": "The task is of an older version, or the plan no longer asks for it"},
    },
)
def patch_task(
    task_id: int,
    body: TaskPatch,
    user: User = Depends(require_applicant),
    conn: psycopg.Connection = Depends(get_conn, scope="function"),
    today: date = Depends(get_today),
) -> TaskChanged:
    """Save the flag, then recompute the roadmap. The answer is the task in the version that is
    current afterwards, which may be a new one: use its `id` from now on."""
    try:
        task, roadmap_id, version = roadmaps.set_done(conn, user.id, task_id, body.done, today)
    except roadmaps.TaskNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task not found") from None
    except roadmaps.SupersededTask:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "The roadmap has a newer version; read it again"
        ) from None
    except roadmaps.KeptTask:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "The current plan no longer asks for this task"
        ) from None
    return TaskChanged(task=task, roadmap_id=roadmap_id, version=version)
