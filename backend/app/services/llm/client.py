"""Provider-agnostic LLM client: send messages, get back a validated Pydantic object.

Every provider in providers.PROVIDERS speaks the OpenAI chat-completions API, so this wraps the openai SDK
pointed at the configured base_url. All SDK details and error mapping live here; callers (like the intent
extractor) only deal with prompts, schemas and the errors below.
"""

from typing import Any, TypeVar

import openai
from pydantic import BaseModel, ValidationError

from app.services.llm.providers import LLMConfig

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    """Base class for LLM call failures."""


class LLMUnavailableError(LLMError):
    """The provider could not be reached or returned an API error (timeouts, rate limits, 5xx)."""


class InvalidLLMOutputError(LLMError):
    """The provider answered, but not with a valid object (refusal, truncation, bad schema)."""


class LLMClient:
    def __init__(self, sdk_client: Any, config: LLMConfig) -> None:
        self._sdk = sdk_client
        self.config = config

    @classmethod
    def from_config(cls, config: LLMConfig) -> "LLMClient":
        sdk = openai.OpenAI(api_key=config.api_key, base_url=config.base_url, max_retries=1)
        return cls(sdk, config)

    @property
    def model(self) -> str:
        return self.config.model

    def parse(self, messages: list[dict[str, str]], schema: type[T]) -> T:
        """Structured completion: the reply must match `schema`. Raises LLMUnavailableError or InvalidLLMOutputError."""
        try:
            completion = self._sdk.beta.chat.completions.parse(
                model=self.config.model,
                messages=messages,
                response_format=schema,
                temperature=self.config.temperature,
                timeout=self.config.timeout_seconds,
                extra_body=self.config.request_params or None,
            )
        except openai.APIError as exc:
            raise LLMUnavailableError(f"{type(exc).__name__}: {exc}") from exc
        except (openai.OpenAIError, ValidationError) as exc:  # e.g. length/content-filter finish, schema mismatch
            raise InvalidLLMOutputError(f"{type(exc).__name__}: {exc}") from exc

        message = completion.choices[0].message
        if getattr(message, "refusal", None):
            raise InvalidLLMOutputError("model refused")
        parsed = getattr(message, "parsed", None)
        if parsed is None:
            raise InvalidLLMOutputError("no parsed output")
        try:
            # Re-validate: never trust the provider's object without our own checks.
            return schema.model_validate(parsed.model_dump() if hasattr(parsed, "model_dump") else parsed)
        except ValidationError as exc:
            raise InvalidLLMOutputError(str(exc)) from exc
