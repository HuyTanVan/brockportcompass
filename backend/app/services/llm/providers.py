"""LLM providers, and the LLM_* settings resolved into one LLMConfig.

Every provider here speaks the OpenAI chat-completions API, so one client (openai SDK + base_url)
covers them all; a Provider only describes how to reach it and what it supports. To add one, add an
entry to PROVIDERS. The extractor needs structured outputs (a JSON schema in response_format); check
that the model you pick supports it, or the eval will show schema errors.
"""

import logging
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping

from app.core.config import Settings

logger = logging.getLogger(__name__)

CLOUD_TIMEOUT_SECONDS = 20.0
LOCAL_TIMEOUT_SECONDS = 120.0  # CPU inference is slow

# Turns off the reasoning step on servers that accept OpenAI's reasoning_effort with "none".
# Verified on Ollama 0.40 with qwen3: the "/no_think" prompt text and `think: false` are both ignored
# on its /v1 endpoint; only this works (~25 s -> ~3 s per call).
REASONING_EFFORT_NONE: Mapping[str, Any] = MappingProxyType({"reasoning_effort": "none"})


class LLMNotConfiguredError(Exception):
    pass


@dataclass(frozen=True)
class Provider:
    """How to reach one OpenAI-compatible provider."""

    name: str
    base_url: str | None = None  # None = the openai SDK's default (api.openai.com)
    needs_api_key: bool = True
    default_timeout: float = CLOUD_TIMEOUT_SECONDS
    # Extra request fields that disable "thinking"; None = this provider has no such switch.
    no_think_params: Mapping[str, Any] | None = None

    def resolve_base_url(self, settings: Settings) -> str | None:
        return settings.llm_base_url or self.base_url


@dataclass(frozen=True)
class OllamaProvider(Provider):
    """Local Ollama: no key, and the endpoint comes from OLLAMA_HOST (Docker points it at the host)."""

    def resolve_base_url(self, settings: Settings) -> str | None:
        return settings.llm_base_url or settings.ollama_host.rstrip("/") + "/v1"


@dataclass(frozen=True)
class CustomProvider(Provider):
    """Any other OpenAI-compatible server; LLM_BASE_URL is required."""

    def resolve_base_url(self, settings: Settings) -> str | None:
        if not settings.llm_base_url:
            raise LLMNotConfiguredError("Provider 'custom' needs LLM_BASE_URL.")
        return settings.llm_base_url


PROVIDERS: dict[str, Provider] = {
    p.name: p
    for p in (
        Provider("openai"),
        OllamaProvider("ollama", needs_api_key=False, default_timeout=LOCAL_TIMEOUT_SECONDS,
                       no_think_params=REASONING_EFFORT_NONE),
        Provider("gemini", "https://generativelanguage.googleapis.com/v1beta/openai/",
                 no_think_params=REASONING_EFFORT_NONE),
        Provider("groq", "https://api.groq.com/openai/v1", no_think_params=REASONING_EFFORT_NONE),
        Provider("openrouter", "https://openrouter.ai/api/v1"),
        Provider("deepseek", "https://api.deepseek.com/v1"),
        Provider("mistral", "https://api.mistral.ai/v1"),
        Provider("together", "https://api.together.xyz/v1"),
        CustomProvider("custom"),
    )
}  # fmt: skip


@dataclass(frozen=True)
class LLMConfig:
    provider: str
    model: str
    api_key: str
    base_url: str | None
    timeout_seconds: float
    temperature: float = 0.0
    # Extra fields sent with every request (e.g. the no-think switch). Not hashed: dicts aren't hashable,
    # and the other fields already identify the config for caching.
    request_params: dict[str, Any] = field(default_factory=dict, hash=False)


def get_provider(name: str) -> Provider:
    if not name.strip():
        raise LLMNotConfiguredError(f"Set LLM_PROVIDER to enable chat. Use one of: {', '.join(PROVIDERS)}.")
    provider = PROVIDERS.get(name.strip().lower())
    if provider is None:
        raise LLMNotConfiguredError(f"Unknown LLM_PROVIDER '{name}'. Use one of: {', '.join(PROVIDERS)}.")
    return provider


def resolve_llm_config(settings: Settings) -> LLMConfig:
    provider = get_provider(settings.llm_provider)
    if not settings.llm_model:
        raise LLMNotConfiguredError("Set LLM_MODEL to enable chat.")
    if provider.needs_api_key and not settings.llm_api_key:
        raise LLMNotConfiguredError(f"Set LLM_API_KEY for provider '{provider.name}' to enable chat.")

    return LLMConfig(
        provider=provider.name,
        model=settings.llm_model,
        api_key=settings.llm_api_key or "local",  # the openai client needs a non-empty key; Ollama ignores it
        base_url=provider.resolve_base_url(settings),
        timeout_seconds=settings.llm_timeout_seconds or provider.default_timeout,
        temperature=settings.llm_temperature,
        request_params=_request_params(provider, settings),
    )


def _request_params(provider: Provider, settings: Settings) -> dict[str, Any]:
    no_think = settings.llm_no_think
    if no_think is None:  # auto: qwen3 thinks by default, which is slow and not needed for extraction
        no_think = "qwen3" in settings.llm_model.lower() and provider.no_think_params is not None
    if not no_think:
        return {}
    if provider.no_think_params is None:
        logger.warning("LLM_NO_THINK is set but provider '%s' has no no-think switch; ignoring it.", provider.name)
        return {}
    return dict(provider.no_think_params)
