"""Provider-neutral types of the LLM interface (DIP-44).

Code that needs a language model depends on `LLMClient` and these types, never on a vendor SDK.
A provider (`AnthropicProvider`, `FakeProvider`) turns an `LLMRequest` into a `ProviderReply` or
raises one of the `LLMError` classes below; `LLMClient` adds the call record.

Every call, successful or not, produces a `CallRecord` with the provider, the configured model
name and version, and the model the provider reports as having served it, so evaluation runs can
be grouped by model. The record never contains the prompt or the reply.
"""

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Protocol, Tuple

# --- requests and replies -----------------------------------------------------------------------

ROLES = ("user", "assistant")
_PURPOSE = re.compile(r"^[a-z][a-z0-9_-]{0,39}$")


@dataclass(frozen=True)
class Message:
    role: str  # "user" or "assistant"
    content: str

    def __post_init__(self) -> None:
        if self.role not in ROLES:
            raise ValueError("A message role is 'user' or 'assistant'")
        if not self.content.strip():
            raise ValueError("A message must not be empty")


@dataclass(frozen=True)
class LLMRequest:
    """One completion request. `purpose` names the feature (for example "onboarding" or
    "advisor"); it is recorded with the call so evaluation can tell the features apart."""

    messages: Tuple[Message, ...]
    system: Optional[str] = None
    max_tokens: Optional[int] = None  # None: the configured default
    purpose: str = "unspecified"

    def __post_init__(self) -> None:
        object.__setattr__(self, "messages", tuple(self.messages))
        if not self.messages:
            raise ValueError("A request needs at least one message")
        if self.messages[0].role != "user":
            raise ValueError("The first message must come from the user")
        for before, after in zip(self.messages, self.messages[1:]):
            if before.role == after.role:
                raise ValueError("Messages must alternate between user and assistant")
        if self.max_tokens is not None and self.max_tokens < 1:
            raise ValueError("max_tokens must be positive")
        if not _PURPOSE.match(self.purpose):
            raise ValueError("purpose is a short lower-case name, for example 'advisor'")

    @classmethod
    def ask(cls, text: str, system: Optional[str] = None, **options) -> "LLMRequest":
        """A request with one user message."""
        return cls(messages=(Message("user", text),), system=system, **options)


# How the model stopped: "end" (finished), "max_tokens" (cut off by the limit), "other".
STOP_REASONS = ("end", "max_tokens", "other")


@dataclass(frozen=True)
class ProviderReply:
    """What a provider returns for a successful call."""

    text: str
    stop_reason: str
    served_model: Optional[str] = None  # the model the provider reports; None if unknown
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    request_id: Optional[str] = None

    def __post_init__(self) -> None:
        if self.stop_reason not in STOP_REASONS:
            raise ValueError("Unknown stop reason: %r" % (self.stop_reason,))


@dataclass(frozen=True)
class CallRecord:
    """What is recorded for every call, for evaluation and monitoring. No prompt, no reply."""

    call_id: str
    purpose: str
    provider: str
    model: str  # the configured model name, as sent
    model_version: str  # the configured version label; the model name when none is set
    served_model: Optional[str]  # what the provider reports; may differ, for example a fallback
    outcome: str  # "ok" or the error code
    started_at: datetime
    duration_ms: int
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    stop_reason: Optional[str] = None
    request_id: Optional[str] = None
    error_type: Optional[str] = None  # class name of the provider's error, never its message


@dataclass(frozen=True)
class LLMResponse:
    text: str
    stop_reason: str
    call: CallRecord

    @property
    def truncated(self) -> bool:
        return self.stop_reason == "max_tokens"


# --- errors -------------------------------------------------------------------------------------


class LLMError(Exception):
    """A controlled failure of an LLM call. `message` is safe to log and to show; it never holds
    the provider's own message, a key or the prompt. `retryable` says whether trying again later
    may help (the provider has already retried as configured)."""

    code = "internal"
    retryable = False
    default_message = "The language model call failed"

    def __init__(self, message: Optional[str] = None, *, error_type: Optional[str] = None):
        super().__init__(message or self.default_message)
        self.message = message or self.default_message
        self.error_type = error_type
        self.call: Optional[CallRecord] = None


class LLMTimeout(LLMError):
    code, retryable = "timeout", True
    default_message = "The language model did not answer in time"


class LLMUnavailable(LLMError):
    code, retryable = "unavailable", True
    default_message = "The language model service is unavailable"


class LLMRateLimited(LLMError):
    code, retryable = "rate_limited", True
    default_message = "Too many requests to the language model service"


class LLMConfigurationError(LLMError):
    code = "configuration"
    default_message = "The language model is not configured correctly"


class LLMRequestRejected(LLMError):
    code = "rejected"
    default_message = "The language model service rejected the request"


class LLMRefused(LLMError):
    code = "refused"
    default_message = "The language model declined to answer"


# --- providers and recorders --------------------------------------------------------------------


class LLMProvider(Protocol):
    name: str

    def complete(self, request: LLMRequest, model: str, max_tokens: int) -> ProviderReply:
        """Return the reply or raise an LLMError subclass. Timeouts and retries are the
        provider's, as configured when it was built."""


class CallRecorder(Protocol):
    def record(self, call: CallRecord) -> None:
        """Store or emit one call record."""
