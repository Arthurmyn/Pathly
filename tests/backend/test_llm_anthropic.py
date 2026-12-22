"""The Claude API provider (DIP-44), run through the real SDK against a mock HTTP transport:
the request it sends, the reply it reads, its retries and timeouts, and how every failure ends
as a controlled error. No network and no key."""

import json

import pytest

anthropic = pytest.importorskip("anthropic")  # the SDK needs Python 3.10+
httpx2 = pytest.importorskip("httpx2")

from app.llm import (  # noqa: E402
    LLMClient,
    LLMConfigurationError,
    LLMError,
    LLMRateLimited,
    LLMRefused,
    LLMRequest,
    LLMRequestRejected,
    LLMSettings,
    LLMTimeout,
    LLMUnavailable,
    MemoryRecorder,
    Message,
    ModelConfig,
)
from app.llm.anthropic_provider import FALLBACK_BETA, AnthropicProvider  # noqa: E402
from app.llm.config import build_provider  # noqa: E402

MODEL = "claude-opus-5-5"
PROVIDER_SECRET = "provider-message-with-details"


def reply(text="Hello", stop_reason="end_turn", model=MODEL, **extra):
    body = {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": [
            {"type": "thinking", "thinking": "", "signature": "sig"},
            {"type": "text", "text": text},
        ],
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 12, "output_tokens": 4},
    }
    body.update(extra)
    return httpx2.Response(200, headers={"request-id": "req_123"}, json=body)


def failure(status, kind="api_error"):
    return httpx2.Response(
        status,
        headers={"retry-after-ms": "1"},  # keep the SDK's waits between retries short
        json={"type": "error", "error": {"type": kind, "message": PROVIDER_SECRET}},
    )


class Server:
    """A scripted Messages API: answers each request with the next response or exception."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests = []

    def __call__(self, request):
        self.requests.append(request)
        step = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if isinstance(step, Exception):
            raise step
        return step

    def body(self, index=0):
        return json.loads(self.requests[index].content)


def llm(server, version=None, **options):
    options.setdefault("max_retries", 0)
    provider = AnthropicProvider(
        api_key="sk-ant-test-not-real",
        http_client=httpx2.Client(transport=httpx2.MockTransport(server)),
        **options,
    )
    recorder = MemoryRecorder()
    return LLMClient(provider, ModelConfig(MODEL, version, 1000), recorder), recorder


def ask(client, text="Do I meet the GPA rule?"):
    return client.complete(
        LLMRequest.ask(text, system="Answer from the records.", purpose="advisor")
    )


# --- the request and the reply ------------------------------------------------------------------


def test_a_call_sends_the_model_messages_and_limits_and_reads_the_reply():
    server = Server(reply("Yes, ", model=MODEL))
    client, recorder = llm(server, version="2026-12")
    conversation = LLMRequest(
        messages=(Message("user", "Hi"), Message("assistant", "Hello"), Message("user", "GPA?")),
        system="Answer from the records.",
        max_tokens=300,
        purpose="advisor",
    )
    response = client.complete(conversation)
    sent = server.body()
    assert sent["model"] == MODEL and sent["max_tokens"] == 300
    assert sent["system"] == "Answer from the records."
    assert sent["messages"] == [
        {"role": "user", "content": "Hi"},
        {"role": "assistant", "content": "Hello"},
        {"role": "user", "content": "GPA?"},
    ]
    assert sent["fallbacks"] == "default"
    assert FALLBACK_BETA in server.requests[0].headers["anthropic-beta"]
    assert "sk-ant-test-not-real" in server.requests[0].headers["authorization"]
    assert "output_config" not in sent  # the provider's default effort

    assert response.text == "Yes, " and response.stop_reason == "end"  # thinking is skipped
    call = recorder.calls[0]
    assert (call.provider, call.model, call.model_version, call.served_model) == (
        "anthropic",
        MODEL,
        "2026-12",
        MODEL,
    )
    assert (call.input_tokens, call.output_tokens, call.request_id) == (12, 4, "req_123")


def test_the_model_that_actually_answered_is_recorded():
    server = Server(reply("Answer", model="claude-opus-5"))  # a fallback model served the call
    client, recorder = llm(server)
    ask(client)
    assert (recorder.calls[0].model, recorder.calls[0].served_model) == (MODEL, "claude-opus-5")


def test_without_the_fallback_the_plain_endpoint_is_used_and_effort_is_sent():
    server = Server(reply())
    client, _ = llm(server, refusal_fallback=False, effort="low")
    ask(client)
    sent = server.body()
    assert "fallbacks" not in sent and "anthropic-beta" not in server.requests[0].headers
    assert sent["output_config"] == {"effort": "low"}


@pytest.mark.parametrize(
    "stop_reason, ours",
    [
        ("end_turn", "end"),
        ("stop_sequence", "end"),
        ("max_tokens", "max_tokens"),
        ("model_context_window_exceeded", "max_tokens"),
        ("pause_turn", "other"),
    ],
)
def test_stop_reasons_are_mapped(stop_reason, ours):
    client, _ = llm(Server(reply(stop_reason=stop_reason)))
    assert ask(client).stop_reason == ours


def test_a_refusal_is_a_controlled_error():
    server = Server(
        reply(
            text="",
            stop_reason="refusal",
            stop_details={"type": "refusal", "category": None, "explanation": None},
        )
    )
    client, recorder = llm(server)
    with pytest.raises(LLMRefused) as caught:
        ask(client)
    assert caught.value.call.outcome == "refused" and recorder.calls[0].model == MODEL


# --- failures -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "status, kind, ours",
    [
        (400, "invalid_request_error", LLMRequestRejected),
        (401, "authentication_error", LLMConfigurationError),
        (402, "billing_error", LLMConfigurationError),
        (403, "permission_error", LLMConfigurationError),
        (404, "not_found_error", LLMConfigurationError),
        (413, "request_too_large", LLMRequestRejected),
        (422, "invalid_request_error", LLMRequestRejected),
        (429, "rate_limit_error", LLMRateLimited),
        (500, "api_error", LLMUnavailable),
        (503, "api_error", LLMUnavailable),
        (504, "timeout_error", LLMTimeout),
        (529, "overloaded_error", LLMUnavailable),
        (418, "unknown_error", LLMRequestRejected),
    ],
)
def test_every_http_failure_ends_as_a_controlled_error(status, kind, ours):
    client, recorder = llm(Server(failure(status, kind)))
    with pytest.raises(LLMError) as caught:
        ask(client)
    error = caught.value
    assert type(error) is ours
    assert PROVIDER_SECRET not in str(error) and error.__cause__ is None
    assert error.call.outcome == error.code and error.call.model == MODEL
    assert error.call.error_type and error.call.error_type.endswith("Error")
    assert recorder.calls == [error.call]


@pytest.mark.parametrize(
    "exception, ours",
    [
        (httpx2.ReadTimeout("slow"), LLMTimeout),
        (httpx2.ConnectError("refused"), LLMUnavailable),
    ],
)
def test_network_failures_end_as_controlled_errors(exception, ours):
    client, _ = llm(Server(exception))
    with pytest.raises(ours) as caught:
        ask(client)
    assert caught.value.retryable


def test_retries_follow_the_configuration_and_a_later_success_counts():
    server = Server(failure(529, "overloaded_error"), failure(529, "overloaded_error"), reply())
    client, recorder = llm(server, max_retries=2)
    assert ask(client).text == "Hello"
    assert len(server.requests) == 3
    assert [c.outcome for c in recorder.calls] == ["ok"]  # one call, retried inside


def test_no_retries_means_one_attempt():
    server = Server(failure(429, "rate_limit_error"), reply())
    client, _ = llm(server, max_retries=0)
    with pytest.raises(LLMRateLimited):
        ask(client)
    assert len(server.requests) == 1


def test_retries_stop_at_the_configured_number():
    server = Server(failure(500))
    client, _ = llm(server, max_retries=1)
    with pytest.raises(LLMUnavailable):
        ask(client)
    assert len(server.requests) == 2


def test_errors_that_retrying_cannot_fix_are_not_retried():
    server = Server(failure(400, "invalid_request_error"), reply())
    client, _ = llm(server, max_retries=3)
    with pytest.raises(LLMRequestRejected):
        ask(client)
    assert len(server.requests) == 1


def test_the_timeout_and_retries_reach_the_sdk_client():
    provider = AnthropicProvider(
        api_key="sk-ant-test-not-real", timeout_seconds=12.5, max_retries=3
    )
    assert provider._client.timeout == 12.5 and provider._client.max_retries == 3


def test_the_configured_provider_is_built_from_settings(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-not-real")
    settings = LLMSettings(
        _env_file=None, provider="anthropic", timeout_seconds=9, max_retries=1, effort="high"
    )
    provider = build_provider(settings)
    assert isinstance(provider, AnthropicProvider)
    assert provider._client.timeout == 9 and provider._client.max_retries == 1
    assert provider._effort == "high" and provider._refusal_fallback is True
