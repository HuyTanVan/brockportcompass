"""OpenAIIntentExtractor with a fake client — no network, no paid API calls."""

from types import SimpleNamespace
from typing import Any

import httpx
import openai
import pytest

from app.schemas.chat import Constraints, ExtractedIntent
from app.services.llm import prompts
from app.services.llm.intent_extractor import InvalidLLMOutputError, LLMUnavailableError, OpenAIIntentExtractor

VALID = {
    "intent": "find_food",
    "budget": 12.0,
    "available_time_minutes": 20,
    "food_preference": ["asian"],
    "service_type": None,
    "transportation": "walking",
    "open_now": True,
    "accessibility_requirements": None,
    "location_reference": "current_location",
    "follow_up_action": "new_request",
    "remove_constraints": None,
    "prefer_closer": None,
    "clarification_question": None,
}


class FakeClient:
    """Mimics client.beta.chat.completions.parse(...)."""

    def __init__(self, parsed: Any = None, refusal: str | None = None, error: Exception | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self._parsed, self._refusal, self._error = parsed, refusal, error
        self.beta = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(parse=self._parse)))

    def _parse(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if self._error:
            raise self._error
        message = SimpleNamespace(parsed=self._parsed, refusal=self._refusal)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def test_valid_output_is_returned_and_request_is_well_formed() -> None:
    client = FakeClient(parsed=ExtractedIntent(**VALID))
    result = OpenAIIntentExtractor(client, "test-model").extract("I'm hungry, $12, 20 min, Asian", None)
    assert result == ExtractedIntent(**VALID)

    call = client.calls[0]
    assert call["model"] == "test-model" and call["response_format"] is ExtractedIntent and call["temperature"] == 0
    assert call["messages"][0]["content"] == prompts.INTENT_SYSTEM_PROMPT
    assert "PREVIOUS REQUEST: none" in call["messages"][1]["content"]


def test_previous_constraints_are_sent() -> None:
    client = FakeClient(parsed=ExtractedIntent(**VALID))
    OpenAIIntentExtractor(client, "m").extract("only asian", Constraints(budget=12))
    assert '"budget":12.0' in client.calls[0]["messages"][1]["content"]


def test_refusal_is_invalid_output() -> None:
    with pytest.raises(InvalidLLMOutputError):
        OpenAIIntentExtractor(FakeClient(refusal="I can't help with that"), "m").extract("x", None)


def test_missing_parsed_is_invalid_output() -> None:
    with pytest.raises(InvalidLLMOutputError):
        OpenAIIntentExtractor(FakeClient(parsed=None), "m").extract("x", None)


def test_output_failing_validation_is_rejected() -> None:
    bad = {**VALID, "intent": "order_pizza", "budget": "lots"}
    with pytest.raises(InvalidLLMOutputError):
        OpenAIIntentExtractor(FakeClient(parsed=bad), "m").extract("x", None)


@pytest.mark.parametrize(
    "error",
    [
        openai.APITimeoutError(request=httpx.Request("POST", "https://api.openai.com/v1/chat/completions")),
        openai.APIConnectionError(request=httpx.Request("POST", "https://api.openai.com/v1/chat/completions")),
        openai.RateLimitError(
            "rate limited",
            response=httpx.Response(429, request=httpx.Request("POST", "https://api.openai.com")),
            body=None,
        ),
    ],
)
def test_api_errors_are_unavailable(error: Exception) -> None:
    with pytest.raises(LLMUnavailableError):
        OpenAIIntentExtractor(FakeClient(error=error), "m").extract("x", None)
