"""`LLMClient`: the one object application code calls (DIP-44).

It sends a request through the configured provider, turns any failure into an `LLMError`, and
records every call (success or failure) with the model name and version.
"""

import dataclasses
import json
import logging
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List, Optional

from app.llm.base import (
    CallRecord,
    CallRecorder,
    LLMError,
    LLMProvider,
    LLMRequest,
    LLMResponse,
    ProviderReply,
)

log = logging.getLogger("pathly.llm")


@dataclass(frozen=True)
class ModelConfig:
    """The model a client uses. `version` is a label recorded with each call (for example a
    dated snapshot name or "2026-12"); without one the model name is recorded as the version."""

    name: str
    version: Optional[str] = None
    max_tokens: int = 16000

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("The model name must not be empty")
        if self.max_tokens < 1:
            raise ValueError("max_tokens must be positive")

    @property
    def version_label(self) -> str:
        return self.version or self.name


class LogRecorder:
    """Writes one JSON line per call to the `pathly.llm` log. Holds no prompt and no reply."""

    def record(self, call: CallRecord) -> None:
        log.info("llm_call %s", json.dumps(_as_dict(call), sort_keys=True))


class MemoryRecorder:
    """Keeps the records in a list, for tests and evaluation scripts."""

    def __init__(self) -> None:
        self.calls: List[CallRecord] = []

    def record(self, call: CallRecord) -> None:
        self.calls.append(call)


def _as_dict(call: CallRecord) -> dict:
    data = dataclasses.asdict(call)
    data["started_at"] = call.started_at.isoformat()
    return data


class LLMClient:
    def __init__(
        self,
        provider: LLMProvider,
        model: ModelConfig,
        recorder: Optional[CallRecorder] = None,
    ) -> None:
        self.provider = provider
        self.model = model
        self.recorder = recorder or LogRecorder()

    def complete(self, request: LLMRequest) -> LLMResponse:
        """Return the reply, or raise an LLMError whose `call` holds the record of the call."""
        started_at, start = datetime.now(timezone.utc), time.monotonic()
        max_tokens = request.max_tokens or self.model.max_tokens
        try:
            reply = self.provider.complete(request, self.model.name, max_tokens)
        except LLMError as error:
            error.call = self._record(request, started_at, start, None, error)
            raise
        except Exception as unexpected:  # a provider bug must still end as a controlled error
            log.exception("LLM provider %s failed unexpectedly", self.provider.name)
            error = LLMError(error_type=type(unexpected).__name__)
            error.call = self._record(request, started_at, start, None, error)
            raise error from None
        call = self._record(request, started_at, start, reply, None)
        return LLMResponse(text=reply.text, stop_reason=reply.stop_reason, call=call)

    def _record(
        self,
        request: LLMRequest,
        started_at: datetime,
        start: float,
        reply: Optional[ProviderReply],
        error: Optional[LLMError],
    ) -> CallRecord:
        call = CallRecord(
            call_id=str(uuid.uuid4()),
            purpose=request.purpose,
            provider=self.provider.name,
            model=self.model.name,
            model_version=self.model.version_label,
            served_model=reply.served_model if reply else None,
            outcome="ok" if error is None else error.code,
            started_at=started_at,
            duration_ms=max(0, round((time.monotonic() - start) * 1000)),
            input_tokens=reply.input_tokens if reply else None,
            output_tokens=reply.output_tokens if reply else None,
            stop_reason=reply.stop_reason if reply else None,
            request_id=reply.request_id if reply else None,
            error_type=error.error_type if error else None,
        )
        try:
            self.recorder.record(call)
        except Exception:  # recording must never break the call itself; it is logged
            log.exception("Could not record LLM call %s", call.call_id)
        return call
