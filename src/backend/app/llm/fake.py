"""`FakeProvider`: a scripted provider for tests and for running Pathly without an LLM account."""

from typing import Callable, Iterable, List, Optional, Tuple, Union

from app.llm.base import LLMError, LLMRequest, ProviderReply

Step = Union[str, ProviderReply, LLMError, Callable[[LLMRequest], Union[str, ProviderReply]]]

DEFAULT_REPLY = "This is a fake reply: no language model is connected."


class FakeProvider:
    """Answers with the scripted steps in order, then with `default`.

    A step is a text, a full `ProviderReply`, an `LLMError` to raise, or a function of the
    request. Every request is kept in `requests` together with the model and token limit."""

    name = "fake"

    def __init__(
        self,
        steps: Iterable[Step] = (),
        default: Optional[str] = DEFAULT_REPLY,
        served_model: str = "fake-model",
    ) -> None:
        self._steps: List[Step] = list(steps)
        self._default = default
        self._served_model = served_model
        self.requests: List[Tuple[LLMRequest, str, int]] = []

    def complete(self, request: LLMRequest, model: str, max_tokens: int) -> ProviderReply:
        self.requests.append((request, model, max_tokens))
        if self._steps:
            step = self._steps.pop(0)
        elif self._default is not None:
            step = self._default
        else:
            raise AssertionError("FakeProvider ran out of scripted replies")
        if callable(step):
            step = step(request)
        if isinstance(step, LLMError):
            raise step
        if isinstance(step, ProviderReply):
            return step
        return ProviderReply(
            text=step,
            stop_reason="end",
            served_model=self._served_model,
            input_tokens=sum(len(m.content.split()) for m in request.messages),
            output_tokens=len(step.split()),
        )
