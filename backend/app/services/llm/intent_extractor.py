"""Turns a chat message into a validated ExtractedIntent.

The extractor is an interface so tests (and other providers) can replace OpenAI. The OpenAI output is
untrusted: it is parsed with structured outputs and then validated by Pydantic.
"""

import logging
import time
from functools import lru_cache
from typing import Any, Protocol

import openai
from pydantic import ValidationError

from app.core.config import get_settings
from app.schemas.chat import Constraints, ExtractedIntent
from app.services.llm import prompts

logger = logging.getLogger(__name__)


class IntentExtractionError(Exception):
    """Base class for extraction failures."""


class LLMUnavailableError(IntentExtractionError):
    """The provider could not be reached or returned an API error (timeouts, rate limits, 5xx)."""


class InvalidLLMOutputError(IntentExtractionError):
    """The provider answered, but not with a valid ExtractedIntent (refusal, truncation, bad schema)."""


class IntentExtractor(Protocol):
    def extract(self, message: str, previous: Constraints | None) -> ExtractedIntent: ...


class OpenAIIntentExtractor:
    def __init__(self, client: Any, model: str, timeout_seconds: float = 20.0) -> None:
        self._client = client
        self._model = model
        self._timeout = get_settings().openai_timeout_seconds if timeout_seconds is None else timeout_seconds

    def extract(self, message: str, previous: Constraints | None) -> ExtractedIntent:
        started = time.monotonic()
        try:
            completion = self._client.beta.chat.completions.parse(
                model=self._model,
                messages=[
                    {"role": "system", "content": prompts.INTENT_SYSTEM_PROMPT},
                    {"role": "user", "content": prompts.user_prompt(message, previous.model_dump_json() if previous else None)},
                ],
                response_format=ExtractedIntent,
                temperature=0,
                timeout=self._timeout,
            )
        except openai.APIError as exc:
            logger.warning("LLM API error (%s, prompt=%s): %s", self._model, prompts.PROMPT_VERSION, type(exc).__name__)
            raise LLMUnavailableError(str(exc)) from exc
        except (openai.OpenAIError, ValidationError) as exc:  # e.g. length/content-filter finish, schema mismatch
            logger.warning("LLM output rejected (%s, prompt=%s): %s", self._model, prompts.PROMPT_VERSION, type(exc).__name__)
            raise InvalidLLMOutputError(str(exc)) from exc

        choice = completion.choices[0].message
        if getattr(choice, "refusal", None):
            raise InvalidLLMOutputError("model refused")
        parsed = getattr(choice, "parsed", None)
        if parsed is None:
            raise InvalidLLMOutputError("no parsed output")
        try:
            # Re-validate: never trust the provider's object without our own checks.
            result = ExtractedIntent.model_validate(parsed.model_dump() if hasattr(parsed, "model_dump") else parsed)
        except ValidationError as exc:
            raise InvalidLLMOutputError(str(exc)) from exc

        # Log diagnostics only — no message text, no key.
        logger.info(
            "intent extracted model=%s prompt=%s intent=%s action=%s ms=%d",
            self._model,
            prompts.PROMPT_VERSION,
            result.intent,
            result.follow_up_action,
            (time.monotonic() - started) * 1000,
        )
        return result


class LLMNotConfiguredError(Exception):
    pass


@lru_cache
def _openai_extractor(api_key: str, model: str, timeout: float) -> OpenAIIntentExtractor:
    return OpenAIIntentExtractor(openai.OpenAI(api_key=api_key, max_retries=1), model, timeout)

# @lru_cache
# def _claude_extractor(api_key: str, model: str, timeout: float) -> OpenAIIntentExtractor:
#     import anthropic
#     return OpenAIIntentExtractor(anthropic.Client(api_key=api_key, timeout=timeout), model, timeout)

# openai
def get_intent_extractor() -> IntentExtractor:
    """FastAPI dependency. Override in tests with a fake extractor."""
    settings = get_settings()
    if not settings.openai_api_key or not settings.openai_model:
        raise LLMNotConfiguredError("Set OPENAI_API_KEY and OPENAI_MODEL to enable chat.")
    return _openai_extractor(settings.openai_api_key, settings.openai_model, settings.openai_timeout_seconds)

# # claude api
# def get_claude_intent_extractor() -> IntentExtractor:
#     """FastAPI dependency. Override in tests with a fake extractor."""
#     settings = get_settings()
#     if not settings.claude_api_key or not settings.claude_model:
#         raise LLMNotConfiguredError("Set CLAUDE_API_KEY and CLAUDE_MODEL to enable chat.")
#     return _claude_extractor(settings.claude_api_key, settings.claude_model, settings.claude_timeout_seconds)