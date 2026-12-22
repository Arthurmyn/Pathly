"""Provider-neutral LLM client (DIP-44). Import from here; see base.py for the contract."""

from app.llm.base import (
    CallRecord,
    CallRecorder,
    LLMConfigurationError,
    LLMError,
    LLMProvider,
    LLMRateLimited,
    LLMRefused,
    LLMRequest,
    LLMRequestRejected,
    LLMResponse,
    LLMTimeout,
    LLMUnavailable,
    Message,
    ProviderReply,
)
from app.llm.client import LLMClient, LogRecorder, MemoryRecorder, ModelConfig
from app.llm.config import LLMSettings, build_client
from app.llm.fake import FakeProvider

__all__ = [
    "CallRecord",
    "CallRecorder",
    "FakeProvider",
    "LLMClient",
    "LLMConfigurationError",
    "LLMError",
    "LLMProvider",
    "LLMRateLimited",
    "LLMRefused",
    "LLMRequest",
    "LLMRequestRejected",
    "LLMResponse",
    "LLMSettings",
    "LLMTimeout",
    "LLMUnavailable",
    "LogRecorder",
    "MemoryRecorder",
    "Message",
    "ModelConfig",
    "ProviderReply",
    "build_client",
]
