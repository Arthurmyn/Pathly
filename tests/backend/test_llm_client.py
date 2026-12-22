"""The provider-neutral LLM client (DIP-44): requests, call records, controlled errors and the
configuration, all with the fake provider (no network, no key)."""

import json
import logging

import pytest
from pydantic import ValidationError

from app.llm import (
    FakeProvider,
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
    LogRecorder,
    MemoryRecorder,
    Message,
    ModelConfig,
    ProviderReply,
    build_client,
)
from app.llm.config import build_provider

ENV = (
    "LLM_PROVIDER",
    "LLM_MODEL",
    "LLM_MODEL_VERSION",
    "LLM_TIMEOUT_SECONDS",
    "LLM_MAX_RETRIES",
    "LLM_MAX_TOKENS",
    "LLM_EFFORT",
    "LLM_REFUSAL_FALLBACK",
    "ANTHROPIC_API_KEY",
)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in ENV:
        monkeypatch.delenv(name, raising=False)


def settings(**values):
    return LLMSettings(_env_file=None, **values)


def client(*steps, version=None, max_tokens=16000, **fake):
    recorder = MemoryRecorder()
    provider = FakeProvider(steps, **fake)
    model = ModelConfig("model-a", version, max_tokens)
    return LLMClient(provider, model, recorder), provider, recorder


# --- requests -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "build",
    [
        lambda: LLMRequest(messages=()),
        lambda: LLMRequest(messages=(Message("assistant", "Hello"),)),
        lambda: LLMRequest(messages=(Message("user", "a"), Message("user", "b"))),
        lambda: LLMRequest.ask("Hi", max_tokens=0),
        lambda: LLMRequest.ask("Hi", purpose="Advisor"),
        lambda: LLMRequest.ask("Hi", purpose=""),
        lambda: Message("system", "Be brief"),
        lambda: Message("user", "   "),
    ],
)
def test_invalid_requests_are_refused_before_any_call(build):
    with pytest.raises(ValueError):
        build()


def test_a_conversation_alternates_and_is_kept_as_a_tuple():
    request = LLMRequest(
        messages=[Message("user", "Hi"), Message("assistant", "Hello"), Message("user", "GPA?")],
        purpose="advisor",
    )
    assert isinstance(request.messages, tuple) and len(request.messages) == 3


# --- successful calls ---------------------------------------------------------------------------


def test_a_reply_comes_back_with_its_call_record():
    llm, provider, recorder = client("Your GPA meets the rule.", served_model="model-a-2026")
    response = llm.complete(LLMRequest.ask("Do I meet it?", system="Be brief", purpose="advisor"))
    assert response.text == "Your GPA meets the rule."
    assert response.stop_reason == "end" and not response.truncated
    call = response.call
    assert (call.provider, call.model, call.model_version, call.served_model) == (
        "fake",
        "model-a",
        "model-a",  # no version configured: the model name is the version
        "model-a-2026",
    )
    assert (call.purpose, call.outcome, call.error_type) == ("advisor", "ok", None)
    assert (call.input_tokens, call.output_tokens) == (4, 5)  # the fake counts words
    assert call.duration_ms >= 0 and call.started_at.tzinfo is not None
    assert recorder.calls == [call]
    request, model, max_tokens = provider.requests[0]
    assert (request.system, model, max_tokens) == ("Be brief", "model-a", 16000)


def test_the_configured_version_is_recorded_with_every_call():
    llm, _, recorder = client("one", "two", version="2026-12")
    llm.complete(LLMRequest.ask("a"))
    llm.complete(LLMRequest.ask("b"))
    assert [c.model_version for c in recorder.calls] == ["2026-12", "2026-12"]
    assert len({c.call_id for c in recorder.calls}) == 2


def test_the_token_limit_comes_from_the_request_or_the_configuration():
    llm, provider, _ = client("a", "b", max_tokens=500)
    llm.complete(LLMRequest.ask("x"))
    llm.complete(LLMRequest.ask("x", max_tokens=50))
    assert [m for _, _, m in provider.requests] == [500, 50]


def test_a_cut_off_reply_is_marked_truncated():
    cut = ProviderReply(text="Partial", stop_reason="max_tokens", served_model="model-a")
    llm, _, recorder = client(cut)
    response = llm.complete(LLMRequest.ask("x"))
    assert response.truncated and recorder.calls[0].stop_reason == "max_tokens"


def test_the_fake_can_answer_from_the_request():
    llm, _, _ = client(lambda request: "echo: " + request.messages[-1].content)
    assert llm.complete(LLMRequest.ask("ping")).text == "echo: ping"


def test_the_fake_answers_with_its_default_after_the_script():
    llm, _, _ = client("scripted")
    assert llm.complete(LLMRequest.ask("x")).text == "scripted"
    assert "fake reply" in llm.complete(LLMRequest.ask("x")).text


def test_a_fake_without_default_fails_loudly_when_the_script_runs_out():
    llm, _, recorder = client(default=None)
    with pytest.raises(LLMError) as caught:
        llm.complete(LLMRequest.ask("x"))
    assert caught.value.code == "internal" and recorder.calls[0].error_type == "AssertionError"


# --- controlled errors --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "error, code, retryable",
    [
        (LLMTimeout(), "timeout", True),
        (LLMUnavailable(), "unavailable", True),
        (LLMRateLimited(), "rate_limited", True),
        (LLMConfigurationError(), "configuration", False),
        (LLMRequestRejected(), "rejected", False),
        (LLMRefused(), "refused", False),
    ],
)
def test_provider_failures_are_raised_as_controlled_errors_and_recorded(error, code, retryable):
    llm, _, recorder = client(error)
    with pytest.raises(LLMError) as caught:
        llm.complete(LLMRequest.ask("x", purpose="onboarding"))
    raised = caught.value
    assert raised is error
    assert (raised.code, raised.retryable) == (code, retryable)
    assert raised.message == type(error).default_message
    assert raised.call is recorder.calls[0]
    assert (raised.call.outcome, raised.call.purpose, raised.call.model) == (
        code,
        "onboarding",
        "model-a",
    )
    assert raised.call.served_model is None and raised.call.input_tokens is None


def test_an_unexpected_provider_exception_becomes_a_controlled_error_without_its_text(caplog):
    def broken(request):
        raise RuntimeError("leaked sk-secret-value and the prompt")

    llm, _, recorder = client(broken)
    with caplog.at_level(logging.ERROR, logger="pathly.llm"), pytest.raises(LLMError) as caught:
        llm.complete(LLMRequest.ask("x"))
    raised = caught.value
    assert type(raised) is LLMError and raised.code == "internal"
    assert "sk-secret" not in str(raised) and raised.__cause__ is None
    assert raised.call.error_type == "RuntimeError" and recorder.calls == [raised.call]
    assert "failed unexpectedly" in caplog.text


def test_a_failing_recorder_does_not_break_the_call(caplog):
    class Broken:
        def record(self, call):
            raise OSError("disk full")

    llm = LLMClient(FakeProvider(["fine"]), ModelConfig("model-a"), Broken())
    with caplog.at_level(logging.ERROR, logger="pathly.llm"):
        assert llm.complete(LLMRequest.ask("x")).text == "fine"
    assert "Could not record LLM call" in caplog.text


def test_the_log_recorder_writes_one_json_line_without_the_prompt_or_reply(caplog):
    llm = LLMClient(FakeProvider(["secret reply"]), ModelConfig("model-a", "v1"), LogRecorder())
    with caplog.at_level(logging.INFO, logger="pathly.llm"):
        llm.complete(LLMRequest.ask("private question", purpose="advisor"))
    (line,) = [r.getMessage() for r in caplog.records if r.getMessage().startswith("llm_call")]
    data = json.loads(line[len("llm_call ") :])
    assert (data["model"], data["model_version"], data["served_model"]) == (
        "model-a",
        "v1",
        "fake-model",
    )
    assert data["outcome"] == "ok" and data["purpose"] == "advisor"
    assert "private question" not in line and "secret reply" not in line


# --- configuration ------------------------------------------------------------------------------


def test_defaults():
    config = settings()
    assert config.provider is None
    assert (config.model, config.model_version) == ("claude-opus-5-5", None)
    assert (config.timeout_seconds, config.max_retries, config.max_tokens) == (60.0, 2, 16000)
    assert config.effort is None and config.refusal_fallback is True


def test_settings_come_from_the_environment(monkeypatch):
    for name, value in {
        "LLM_PROVIDER": "fake",
        "LLM_MODEL": "claude-sonnet-5-5",
        "LLM_MODEL_VERSION": "2026-12",
        "LLM_TIMEOUT_SECONDS": "15",
        "LLM_MAX_RETRIES": "4",
        "LLM_MAX_TOKENS": "2000",
        "LLM_EFFORT": "low",
        "LLM_REFUSAL_FALLBACK": "false",
        "ANTHROPIC_API_KEY": "sk-ant-test-not-real",
    }.items():
        monkeypatch.setenv(name, value)
    config = settings()
    assert (config.provider, config.model, config.model_version) == (
        "fake",
        "claude-sonnet-5-5",
        "2026-12",
    )
    assert (config.timeout_seconds, config.max_retries, config.max_tokens) == (15.0, 4, 2000)
    assert (config.effort, config.refusal_fallback) == ("low", False)
    assert "sk-ant-test-not-real" not in repr(config)  # the key is a secret value
    llm = build_client(config, recorder=MemoryRecorder())
    assert (llm.model.name, llm.model.version_label, llm.model.max_tokens) == (
        "claude-sonnet-5-5",
        "2026-12",
        2000,
    )


@pytest.mark.parametrize(
    "values",
    [
        {"provider": "openai"},
        {"timeout_seconds": 0},
        {"max_retries": -1},
        {"max_retries": 11},
        {"max_tokens": 0},
        {"effort": "extreme"},
        {"model": ""},
    ],
)
def test_invalid_settings_are_refused(values):
    with pytest.raises(ValidationError):
        settings(**values)


def test_a_client_needs_a_provider():
    with pytest.raises(LLMConfigurationError, match="LLM_PROVIDER"):
        build_client(settings())


def test_the_fake_provider_can_be_configured(caplog):
    with caplog.at_level(logging.WARNING, logger="pathly.llm"):
        llm = build_client(settings(provider="fake"), recorder=MemoryRecorder())
    assert isinstance(llm.provider, FakeProvider) and "canned" in caplog.text
    assert llm.complete(LLMRequest.ask("x")).call.provider == "fake"


def test_the_anthropic_provider_needs_a_key():
    pytest.importorskip("anthropic")
    with pytest.raises(LLMConfigurationError, match="ANTHROPIC_API_KEY"):
        build_provider(settings(provider="anthropic"))


def test_any_provider_can_replace_the_configured_one():
    fake = FakeProvider(["from the test"])
    llm = build_client(settings(provider="anthropic"), provider=fake, recorder=MemoryRecorder())
    assert llm.provider is fake
    assert llm.complete(LLMRequest.ask("x")).text == "from the test"


def test_without_the_sdk_the_anthropic_provider_is_a_configuration_error(monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "app.llm.anthropic_provider", None)  # import fails
    with pytest.raises(LLMConfigurationError, match="anthropic package is not installed"):
        build_provider(settings(provider="anthropic", anthropic_api_key="sk-ant-test-not-real"))


@pytest.mark.parametrize("build", [lambda: ModelConfig(" "), lambda: ModelConfig("m", None, 0)])
def test_invalid_model_configs_are_refused(build):
    with pytest.raises(ValueError):
        build()


def test_a_provider_reply_needs_a_known_stop_reason():
    with pytest.raises(ValueError):
        ProviderReply(text="x", stop_reason="refusal")
