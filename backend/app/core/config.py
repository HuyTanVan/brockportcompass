"""Application settings loaded from environment variables (and an optional .env file)."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # env_ignore_empty: Compose passes OPENAI_* as "" when the root .env lacks them; treat that as unset
    # so values in backend/.env still apply.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    app_env: str = "development"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/brockportai"
    openai_api_key: str = ""
    openai_model: str = ""
    openai_timeout_seconds: float = 20.0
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
