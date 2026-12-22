"""Configuration of the LLM client from environment variables (DIP-44).

| Variable | Default | Meaning |
|---|---|---|
| `LLM_PROVIDER` | (none) | `anthropic` or `fake`; building a client without it is an error |
| `LLM_MODEL` | `claude-opus-5-5` | Model name sent to the provider |
| `LLM_MODEL_VERSION` | the model name | Version label recorded with every call |
| `LLM_TIMEOUT_SECONDS` | 60 | Per attempt |
| `LLM_MAX_RETRIES` | 2 | Retries after the first attempt, for errors where retrying can help |
| `LLM_MAX_TOKENS` | 16000 | Default output limit of a request |
| `LLM_EFFORT` | provider default | `low`, `medium`, `high`, `xhigh` or `max` |
| `LLM_REFUSAL_FALLBACK` | true | Let the provider run a declined request on its fallback model |
| `ANTHROPIC_API_KEY` | (none) | Needed by the `anthropic` provider; never logged |
"""

import logging
from typing import Literal, Optional

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.llm.base import CallRecorder, LLMConfigurationError, LLMProvider
from app.llm.client import LLMClient, ModelConfig
from app.llm.fake import FakeProvider

log = logging.getLogger("pathly.llm")


class LLMSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="LLM_", env_file=".env", extra="ignore", populate_by_name=True
    )

    provider: Optional[Literal["anthropic", "fake"]] = None
    model: str = Field("claude-opus-5-5", min_length=1, max_length=100)
    model_version: Optional[str] = Field(None, min_length=1, max_length=100)
    timeout_seconds: float = Field(60.0, gt=0, le=600)
    max_retries: int = Field(2, ge=0, le=10)
    max_tokens: int = Field(16000, ge=1, le=128000)
    effort: Optional[Literal["low", "medium", "high", "xhigh", "max"]] = None
    refusal_fallback: bool = True
    anthropic_api_key: Optional[SecretStr] = Field(None, validation_alias="ANTHROPIC_API_KEY")


def build_provider(settings: LLMSettings) -> LLMProvider:
    if settings.provider is None:
        raise LLMConfigurationError("LLM_PROVIDER is not set")
    if settings.provider == "fake":
        log.warning("LLM_PROVIDER=fake: replies are canned, no language model is called")
        return FakeProvider()
    try:
        from app.llm.anthropic_provider import AnthropicProvider
    except ImportError:
        raise LLMConfigurationError(
            "The anthropic package is not installed (it needs Python 3.10 or later)"
        ) from None
    key = settings.anthropic_api_key.get_secret_value() if settings.anthropic_api_key else ""
    return AnthropicProvider(
        api_key=key,
        timeout_seconds=settings.timeout_seconds,
        max_retries=settings.max_retries,
        effort=settings.effort,
        refusal_fallback=settings.refusal_fallback,
    )


def build_client(
    settings: Optional[LLMSettings] = None,
    provider: Optional[LLMProvider] = None,
    recorder: Optional[CallRecorder] = None,
) -> LLMClient:
    """The client for these settings. Pass `provider` to replace the configured one (tests)."""
    settings = settings or LLMSettings()
    model = ModelConfig(settings.model, settings.model_version, settings.max_tokens)
    return LLMClient(provider or build_provider(settings), model, recorder)


_client: Optional[LLMClient] = None


def get_llm_client() -> LLMClient:
    """FastAPI dependency: the client for the environment's settings, built once. Raises
    LLMConfigurationError while the LLM is not configured; tests override this dependency."""
    global _client
    if _client is None:
        _client = build_client()
    return _client
