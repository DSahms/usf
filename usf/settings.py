"""Application settings (pydantic-settings). Frozen after slice 7.5 (ADR 0009)."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the Unified Software Factory."""

    model_config = SettingsConfigDict(env_prefix="", case_sensitive=False)

    database_url: str
    usf_actor: str | None = None
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    """Return the cached application settings."""
    # Required fields (database_url) come from the environment at runtime;
    # mypy models them as required constructor args.
    return Settings()  # type: ignore[call-arg]
