"""The Claude API as an `LLMProvider` (DIP-44), through the official `anthropic` SDK.

Timeouts and retries are the SDK's: it retries connection errors, 408, 409, 429 and 5xx with
exponential backoff and honours the `retry-after` headers, up to `max_retries` times, so there is
no retry loop here. What still fails after that is mapped to an `LLMError`, most specific first;
the SDK's own message is not passed on (it may quote the request), only its class name.

Needs Python 3.10 or later (the SDK does), which the Docker image has.
"""

from typing import Any, List, Optional

import anthropic

from app.llm.base import (
    LLMConfigurationError,
    LLMError,
    LLMRateLimited,
    LLMRefused,
    LLMRequest,
    LLMRequestRejected,
    LLMTimeout,
    LLMUnavailable,
    ProviderReply,
)

# Server-side refusal fallback: if the model declines for policy reasons, the API itself runs
# the request on a default substitute model; the reply then reports that model.
FALLBACK_BETA = "server-side-fallback-2026-07-01"

_STOP = {
    "end_turn": "end",
    "stop_sequence": "end",
    "max_tokens": "max_tokens",
    "model_context_window_exceeded": "max_tokens",
}


class AnthropicProvider:
    name = "anthropic"

    def __init__(
        self,
        api_key: str,
        timeout_seconds: float = 60.0,
        max_retries: int = 2,
        effort: Optional[str] = None,
        refusal_fallback: bool = True,
        http_client: Any = None,  # an httpx2.Client; tests pass one with a mock transport
    ) -> None:
        if not api_key:
            raise LLMConfigurationError("ANTHROPIC_API_KEY is not set")
        self._client = anthropic.Anthropic(
            api_key=api_key,
            timeout=timeout_seconds,
            max_retries=max_retries,
            http_client=http_client,
        )
        self._effort = effort
        self._refusal_fallback = refusal_fallback

    def complete(self, request: LLMRequest, model: str, max_tokens: int) -> ProviderReply:
        params: dict = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
        }
        if request.system:
            params["system"] = request.system
        if self._effort:
            params["output_config"] = {"effort": self._effort}
        try:
            if self._refusal_fallback:
                message = self._client.beta.messages.create(
                    betas=[FALLBACK_BETA], fallbacks="default", **params
                )
            else:
                message = self._client.messages.create(**params)
        except anthropic.AnthropicError as error:
            raise _controlled(error) from None
        if message.stop_reason == "refusal":
            raise LLMRefused(error_type="refusal")
        return ProviderReply(
            text="".join(b.text for b in message.content if b.type == "text"),
            stop_reason=_STOP.get(message.stop_reason or "", "other"),
            served_model=message.model,
            input_tokens=message.usage.input_tokens,
            output_tokens=message.usage.output_tokens,
            request_id=getattr(message, "_request_id", None),
        )


# Most specific first: a timeout is a connection error, a 504 and a 529 are server errors.
_MAPPING: List[tuple] = [
    (anthropic.APITimeoutError, LLMTimeout),
    (anthropic.APIConnectionError, LLMUnavailable),
    (anthropic.GatewayTimeoutError, LLMTimeout),
    (anthropic.RateLimitError, LLMRateLimited),
    (anthropic.AuthenticationError, LLMConfigurationError),
    (anthropic.PermissionDeniedError, LLMConfigurationError),
    (anthropic.NotFoundError, LLMConfigurationError),  # unknown model, or not available to us
    (anthropic.PaymentRequiredError, LLMConfigurationError),
    (anthropic.CredentialsError, LLMConfigurationError),
    (anthropic.OverloadedError, LLMUnavailable),
    (anthropic.InternalServerError, LLMUnavailable),
    (anthropic.BadRequestError, LLMRequestRejected),
    (anthropic.ContentTooLargeError, LLMRequestRejected),
    (anthropic.UnprocessableEntityError, LLMRequestRejected),
]


def _controlled(error: anthropic.AnthropicError) -> LLMError:
    for sdk_class, ours in _MAPPING:
        if isinstance(error, sdk_class):
            return ours(error_type=type(error).__name__)
    if isinstance(error, anthropic.APIStatusError):
        ours = LLMUnavailable if error.status_code >= 500 else LLMRequestRejected
        return ours(error_type=type(error).__name__)
    return LLMError(error_type=type(error).__name__)
