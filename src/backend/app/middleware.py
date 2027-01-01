"""Request id and access log (DIP-51).

Every request gets an id (`X-Request-ID`, a fresh one unless the caller sent a plain
alphanumeric one) that is returned in the header, put in error bodies and in the access log.
The access log line has the method, the route template, the status, the duration and the id.
It has no query string, no header, no body, no client address, no account id, and not even the
real path: `/applications/17/roadmap` is logged as `/applications/{application_id}/roadmap`.

An exception that escapes a route is logged with its class name and where it was raised, never
its message (a database error message can contain submitted values), and answers 500.
"""

import logging
import re
import time
import traceback
import uuid
from typing import Awaitable, Callable

from fastapi import Request, Response

from app import errors

log = logging.getLogger("pathly.access")
_ID = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def _request_id(request: Request) -> str:
    sent = request.headers.get("x-request-id", "")
    return sent if _ID.match(sent) else uuid.uuid4().hex


def _route(request: Request) -> str:
    route = request.scope.get("route")
    return getattr(route, "path", None) or "unmatched"


def _where(exc: BaseException) -> str:
    frames = traceback.extract_tb(exc.__traceback__)
    last = frames[-1] if frames else None
    return (
        "%s:%d in %s" % (last.filename.rsplit("/", 1)[-1], last.lineno, last.name) if last else ""
    )


async def request_context(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    request_id = _request_id(request)
    request.state.request_id = request_id
    start = time.monotonic()
    fields = {"event": "request", "method": request.method}
    try:
        response = await call_next(request)
    except Exception as exc:  # a route failed: answer 500 here, inside CORS, with the same format
        fields.update(error_type=type(exc).__name__, location=_where(exc))
        response = errors.error_response(500, request_id=request_id)
        level = logging.ERROR
    else:
        level = logging.WARNING if response.status_code >= 500 else logging.INFO
    response.headers["X-Request-ID"] = request_id
    if getattr(request.state, "error_type", None):  # an error the app answered itself (DIP-74)
        fields["error_type"] = request.state.error_type
    fields.update(
        route=_route(request),
        status=response.status_code,
        duration_ms=round((time.monotonic() - start) * 1000),
        request_id=request_id,
    )
    log.log(
        level,
        "%s %s %d",
        request.method,
        fields["route"],
        response.status_code,
        extra={"fields": fields},
    )
    return response
