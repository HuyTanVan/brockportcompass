"""Turns a chat message into a validated ExtractedIntent.

IntentExtractor is the interface (tests swap in a fake). LLMIntentExtractor implements it on top of
LLMClient, so it works with any configured provider; the model output is untrusted and validated there.
"""

import logging
import re
import time
from functools import lru_cache
from typing import Protocol

from app.core.config import get_settings
from app.schemas.chat import Constraints, ExtractedIntent
from app.services.llm import prompts
from app.services.llm.client import InvalidLLMOutputError, LLMClient, LLMError, LLMUnavailableError
from app.services.llm.providers import LLMConfig, LLMNotConfiguredError, resolve_llm_config

# Re-exported so callers can import everything chat-related from here.
__all__ = [
    "IntentExtractor",
    "InvalidLLMOutputError",
    "LLMError",
    "LLMIntentExtractor",
    "LLMNotConfiguredError",
    "LLMUnavailableError",
    "get_intent_extractor",
]

logger = logging.getLogger(__name__)

_NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "hundred": 100,
}  # fmt: skip
# "$12", "$ 12.50", "12 dollars", "ten bucks", "15 usd"
_MONEY = re.compile(r"\$\s*(\d+(?:\.\d+)?)|\b(\d+(?:\.\d+)?|[a-z]+)\s*(?:dollars?|bucks?|usd)\b", re.IGNORECASE)


def stated_amounts(message: str) -> set[float]:
    """Dollar amounts written in the message next to a money word or sign."""
    amounts = set()
    for sign_number, word_number in _MONEY.findall(message):
        text = (sign_number or word_number).lower()
        if text.replace(".", "", 1).isdigit():
            amounts.add(float(text))
        elif text in _NUMBER_WORDS:
            amounts.add(float(_NUMBER_WORDS[text]))
    return amounts


def _drop_unstated_budget(message: str, result: ExtractedIntent) -> ExtractedIntent:
    """Small models take a budget from any number ("x dollars ... 20 minutes" -> 20). Keep it only if stated."""
    if result.budget is None or result.budget in stated_amounts(message):
        return result
    logger.info("dropped budget the message doesn't state (prompt=%s)", prompts.PROMPT_VERSION)
    return result.model_copy(update={"budget": None})


class IntentExtractor(Protocol):
    def extract(self, message: str, previous: Constraints | None) -> ExtractedIntent: ...


class LLMIntentExtractor:
    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm

    def extract(self, message: str, previous: Constraints | None) -> ExtractedIntent:
        started = time.monotonic()
        messages = [
            {"role": "system", "content": prompts.INTENT_SYSTEM_PROMPT},
            {"role": "user", "content": prompts.user_prompt(message, previous.model_dump_json() if previous else None)},
        ]
        try:
            result = self._llm.parse(messages, ExtractedIntent)
        except LLMError as exc:
            # Diagnostics only — no message text, no key.
            logger.warning(
                "intent extraction failed (%s, prompt=%s): %s", self._llm.model, prompts.PROMPT_VERSION, type(exc).__name__
            )
            raise
        result = _drop_unstated_budget(message, result)

        logger.info(
            "intent extracted model=%s prompt=%s intent=%s action=%s ms=%d",
            self._llm.model,
            prompts.PROMPT_VERSION,
            result.intent,
            result.follow_up_action,
            (time.monotonic() - started) * 1000,
        )
        return result


@lru_cache
def _extractor_for(config: LLMConfig) -> LLMIntentExtractor:
    return LLMIntentExtractor(LLMClient.from_config(config))


def get_intent_extractor() -> IntentExtractor:
    """FastAPI dependency. Override in tests with a fake extractor.

    Works with any provider in providers.PROVIDERS, chosen by LLM_PROVIDER / LLM_MODEL / LLM_API_KEY.
    Raises LLMNotConfiguredError if those are missing or invalid.
    """
    return _extractor_for(resolve_llm_config(get_settings()))
