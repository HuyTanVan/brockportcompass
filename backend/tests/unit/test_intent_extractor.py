"""LLMIntentExtractor / LLMClient with a fake SDK client, and provider config — no network, no paid API calls."""

from types import SimpleNamespace
from typing import Any

import httpx
import openai
import pytest

from app.schemas.chat import Constraints, ExtractedIntent
from app.services.llm import prompts
from app.services.llm.client import InvalidLLMOutputError, LLMClient, LLMUnavailableError
from app.services.llm.intent_extractor import LLMIntentExtractor
from app.services.llm.providers import LLMConfig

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


def make_extractor(client: Any, model: str = "m", **params: Any) -> LLMIntentExtractor:
    config = LLMConfig(provider="test", model=model, api_key="k", base_url=None, timeout_seconds=20.0, request_params=params)
    return LLMIntentExtractor(LLMClient(client, config))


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
    result = make_extractor(client, "test-model").extract("I'm hungry, $12, 20 min, Asian", None)
    assert result == ExtractedIntent(**VALID)

    call = client.calls[0]
    assert call["model"] == "test-model" and call["response_format"] is ExtractedIntent and call["temperature"] == 0
    assert call["messages"][0]["content"] == prompts.INTENT_SYSTEM_PROMPT
    assert "PREVIOUS REQUEST: none" in call["messages"][1]["content"]
    assert call["extra_body"] is None  # no provider-specific fields unless configured


def test_previous_constraints_are_sent() -> None:
    client = FakeClient(parsed=ExtractedIntent(**VALID))
    make_extractor(client).extract("only asian", Constraints(budget=12))
    assert '"budget":12.0' in client.calls[0]["messages"][1]["content"]


def test_refusal_is_invalid_output() -> None:
    with pytest.raises(InvalidLLMOutputError):
        make_extractor(FakeClient(refusal="I can't help with that")).extract("x", None)


def test_missing_parsed_is_invalid_output() -> None:
    with pytest.raises(InvalidLLMOutputError):
        make_extractor(FakeClient(parsed=None)).extract("x", None)


def test_output_failing_validation_is_rejected() -> None:
    bad = {**VALID, "intent": "order_pizza", "budget": "lots"}
    with pytest.raises(InvalidLLMOutputError):
        make_extractor(FakeClient(parsed=bad)).extract("x", None)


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
        make_extractor(FakeClient(error=error)).extract("x", None)


def test_request_params_are_sent_as_extra_body() -> None:
    client = FakeClient(parsed=ExtractedIntent(**VALID))
    make_extractor(client, "qwen3:1.7b", reasoning_effort="none").extract("x", None)
    assert client.calls[0]["extra_body"] == {"reasoning_effort": "none"}
    assert client.calls[0]["messages"][0]["content"] == prompts.INTENT_SYSTEM_PROMPT  # no prompt hacks


LLM_ENV = ["LLM_PROVIDER", "LLM_MODEL", "LLM_API_KEY", "LLM_BASE_URL", "LLM_TIMEOUT_SECONDS", "LLM_NO_THINK", "LLM_TEMPERATURE",
           "OPENAI_MODEL", "OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_TIMEOUT_SECONDS", "OLLAMA_HOST"]


@pytest.fixture
def settings_from(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Build Settings from exactly these env vars (nothing from the real environment or backend/.env)."""
    from app.core.config import Settings

    def build(**env: str) -> Settings:
        for name in LLM_ENV:
            monkeypatch.delenv(name, raising=False)
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        return Settings(_env_file=None)

    return build


@pytest.mark.parametrize(
    ("env", "base_url", "timeout", "no_think"),
    [
        ({"LLM_PROVIDER": "openai", "LLM_MODEL": "gpt-x", "LLM_API_KEY": "sk"}, None, 20.0, False),
        ({"LLM_PROVIDER": "ollama", "LLM_MODEL": "qwen3:1.7b"}, "http://localhost:11434/v1", 120.0, True),
        ({"LLM_PROVIDER": "ollama", "LLM_MODEL": "m", "OLLAMA_HOST": "http://host.docker.internal:11434/"},
         "http://host.docker.internal:11434/v1", 120.0, False),
        ({"LLM_PROVIDER": "Groq", "LLM_MODEL": "m", "LLM_API_KEY": "k"}, "https://api.groq.com/openai/v1", 20.0, False),
        ({"LLM_PROVIDER": "custom", "LLM_MODEL": "m", "LLM_API_KEY": "k", "LLM_BASE_URL": "http://x/v1"}, "http://x/v1", 20.0, False),
        ({"LLM_PROVIDER": "openai", "LLM_MODEL": "qwen3:8b", "LLM_API_KEY": "k", "LLM_NO_THINK": "false", "LLM_TIMEOUT_SECONDS": "5"}, None, 5.0, False),
        # OpenAI has no no-think switch: an explicit LLM_NO_THINK is ignored rather than sending a field it rejects.
        ({"LLM_PROVIDER": "openai", "LLM_MODEL": "gpt-x", "LLM_API_KEY": "k", "LLM_NO_THINK": "true"}, None, 20.0, False),
        ({"LLM_PROVIDER": "groq", "LLM_MODEL": "qwen/qwen3-32b", "LLM_API_KEY": "k"}, "https://api.groq.com/openai/v1", 20.0, True),
    ],
)
def test_provider_presets(
    settings_from: Any, env: dict[str, str], base_url: str | None, timeout: float, no_think: bool
) -> None:
    from app.services.llm.providers import resolve_llm_config

    cfg = resolve_llm_config(settings_from(**env))
    assert (cfg.base_url, cfg.timeout_seconds) == (base_url, timeout)
    assert cfg.request_params == ({"reasoning_effort": "none"} if no_think else {})
    assert cfg.api_key  # never empty: the openai client rejects an empty key


@pytest.mark.parametrize(
    "env",
    [
        {"LLM_PROVIDER": "openai", "LLM_MODEL": "gpt-x"},  # cloud provider without a key
        {"LLM_MODEL": "gpt-x", "LLM_API_KEY": "k"},  # no provider: there is no default
        {"LLM_PROVIDER": "ollama"},  # no model
        {"LLM_PROVIDER": "nope", "LLM_MODEL": "m", "LLM_API_KEY": "k"},
        {"LLM_PROVIDER": "custom", "LLM_MODEL": "m", "LLM_API_KEY": "k"},  # custom without a URL
    ],
)
def test_incomplete_config_is_not_configured(settings_from: Any, env: dict[str, str]) -> None:
    from app.services.llm.providers import LLMNotConfiguredError, resolve_llm_config

    with pytest.raises(LLMNotConfiguredError):
        resolve_llm_config(settings_from(**env))


def test_old_openai_env_names_still_work(settings_from: Any) -> None:
    s = settings_from(OPENAI_MODEL="gpt-x", OPENAI_API_KEY="sk-old")
    assert (s.llm_model, s.llm_api_key) == ("gpt-x", "sk-old")


def test_temperature_setting_reaches_the_request(settings_from: Any) -> None:
    from app.services.llm.providers import resolve_llm_config

    cfg = resolve_llm_config(settings_from(LLM_PROVIDER="ollama", LLM_MODEL="m", LLM_TEMPERATURE="0.7"))
    client = FakeClient(parsed=ExtractedIntent(**VALID))
    LLMIntentExtractor(LLMClient(client, cfg)).extract("x", None)
    assert client.calls[0]["temperature"] == 0.7


@pytest.mark.parametrize(
    ("message", "amounts"),
    [
        ("I have $12", {12.0}),
        ("about $ 7.50 left", {7.5}),
        ("15 bucks, 20 minutes", {15.0}),
        ("something under ten dollars", {10.0}),
        ("I have x dollars, back in 20 minutes", set()),
        ("cheap eats", set()),
    ],
)
def test_stated_amounts(message: str, amounts: set[float]) -> None:
    from app.services.llm.intent_extractor import stated_amounts

    assert stated_amounts(message) == amounts


@pytest.mark.parametrize(
    ("message", "model_budget", "kept"),
    [
        ("I'm hungry and have x dollars, I need to be back in 20 minutes", 20.0, None),  # number from the time
        ("I'm hungry and have $12, I need to be back in 20 minutes", 12.0, 12.0),
        ("something under ten dollars", 10.0, 10.0),
    ],
)
def test_budget_must_be_stated_in_the_message(message: str, model_budget: float, kept: float | None) -> None:
    client = FakeClient(parsed=ExtractedIntent(**{**VALID, "budget": model_budget}))
    assert make_extractor(client).extract(message, None).budget == kept
