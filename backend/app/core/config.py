"""Application settings loaded from environment variables (and an optional .env file)."""

from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


# backend/.env, found from this file so it loads no matter which folder you run from.
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    # env_ignore_empty: Compose passes OPENAI_* as "" when the root .env lacks them; treat that as unset
    # so values in backend/.env still apply.
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", env_ignore_empty=True)

    app_env: str = "development"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/brockportai"
    # --- LLM (any OpenAI-compatible provider; see app/services/llm/providers.py) ---
    # To switch provider, change LLM_PROVIDER, LLM_MODEL and LLM_API_KEY. The rest is optional.
    # The old OPENAI_* names still work as aliases for model/key (LLM_PROVIDER is still required).
    # No default: the provider is whatever LLM_PROVIDER says (chat is disabled until it is set).
    llm_provider: str = ""
    llm_model: str = Field("", validation_alias=AliasChoices("LLM_MODEL", "OPENAI_MODEL"))
    llm_api_key: str = Field("", validation_alias=AliasChoices("LLM_API_KEY", "OPENAI_API_KEY"))
    # Overrides the provider's default endpoint (needed for provider "custom").
    llm_base_url: str = Field("", validation_alias=AliasChoices("LLM_BASE_URL", "OPENAI_BASE_URL"))
    # Unset = provider default (20 s for cloud APIs, 120 s for a local model).
    llm_timeout_seconds: float | None = Field(
        None, validation_alias=AliasChoices("LLM_TIMEOUT_SECONDS", "OPENAI_TIMEOUT_SECONDS")
    )
    # Turn off the reasoning step (sent as a request field, see providers.py). Unset = on for qwen3 models.
    llm_no_think: bool | None = None
    # Sampling temperature. 0 = most repeatable output, which is what extraction wants.
    llm_temperature: float = Field(0.0, ge=0.0, le=2.0)
    # Where Ollama listens. Docker Compose sets it to the host machine (host.docker.internal).
    ollama_host: str = "http://localhost:11434"
    # Chat session context (in memory): expiry after inactivity, and max sessions kept.
    session_ttl_minutes: int = 60
    max_sessions: int = 1000
    # Comma-separated list of allowed origins.
    cors_origins: str = "http://localhost:5173"
    # Local time zone used to evaluate destination opening hours.
    campus_timezone: str = "America/New_York"
    data_dir: Path = Path("data")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        

@lru_cache
def get_settings() -> Settings:
    return Settings()
