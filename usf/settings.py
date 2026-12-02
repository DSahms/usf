"""Application settings (pydantic-settings). Frozen after slice 7.5 (ADR 0009)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def load_env_local() -> None:
    """Load .env.local KEY=VALUE lines into os.environ without new dependencies."""
    import os

    path = Path(".env.local")
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


class Settings(BaseSettings):
    """Runtime configuration for the Unified Software Factory."""

    model_config = SettingsConfigDict(env_prefix="", case_sensitive=False)

    database_url: str
    usf_actor: str | None = None
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    """Return the cached application settings."""
    load_env_local()
    # Required fields (database_url) come from the environment at runtime;
    # mypy models them as required constructor args.
    return Settings()  # type: ignore[call-arg]
