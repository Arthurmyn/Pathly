"""One error format for the whole API (DIP-51).

Every error response is JSON with a machine-readable `code`, a human-readable `message` and the
`request_id` that also appears in the access log and the `X-Request-ID` header:

    {"code": "unauthorized", "message": "Not authenticated", "request_id": "...", "detail": ...}

`detail` is what FastAPI has always returned (a string, a list of validation errors without the
submitted values, or an object) and stays for existing clients; new clients read `code` and
`message`. A 500 never carries the exception text.
"""

from typing import Any, Dict, Mapping, Optional

from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

CODES: Dict[int, str] = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "payload_too_large",
    422: "validation_error",
    429: "rate_limited",
    500: "internal_error",
    502: "bad_gateway",
    503: "service_unavailable",
}
MESSAGES: Dict[int, str] = {
    400: "The request could not be understood",
    401: "Authentication is required",
    403: "You are not allowed to do this",
    404: "Not found",
    405: "This method is not allowed here",
    409: "The request conflicts with the current state",
    413: "The request is too large",
    422: "The request is invalid",
    429: "Too many requests",
    500: "An internal error occurred",
    502: "An upstream service failed",
    503: "The service is not available",
}
INTERNAL_ERROR = "internal_error"


def request_id_of(request) -> Optional[str]:
    """The id the request middleware gave this request, if it ran."""
    return getattr(request.state, "request_id", None)


def code_for(status_code: int) -> str:
    return CODES.get(status_code, "http_%d" % status_code)


def message_for(status_code: int) -> str:
    return MESSAGES.get(status_code, "The request failed")


def error_response(
    status_code: int,
    detail: Any = None,
    *,
    code: Optional[str] = None,
    message: Optional[str] = None,
    request_id: Optional[str] = None,
    headers: Optional[Mapping[str, str]] = None,
) -> JSONResponse:
    """The error body. `code` and `message` are taken from `detail` when it is an object that has
    them (as the language model failures do), else from the status."""
    if isinstance(detail, dict):
        code = code or detail.get("code")
        message = message or detail.get("message")
    if message is None and isinstance(detail, str) and status_code != 500:
        message = detail
    body: Dict[str, Any] = {
        "code": code or code_for(status_code),
        "message": message or message_for(status_code),
    }
    if request_id:
        body["request_id"] = request_id
    if detail is not None and status_code != 500:  # a 500 says nothing about its cause
        body["detail"] = jsonable_encoder(detail)
    out = JSONResponse(status_code=status_code, content=body)
    for name, value in (headers or {}).items():
        out.headers[name] = value
    if request_id:
        out.headers["X-Request-ID"] = request_id
    return out
