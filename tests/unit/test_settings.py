"""Slice 1 unit tests — settings."""

from __future__ import annotations

import os

import pytest
from pydantic import ValidationError

from usf.settings import Settings, get_settings


@pytest.fixture
def clean_settings_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Remove USF_/DATABASE_/LOG_LEVEL env vars so tests are hermetic."""
    for key in list(os.environ):
        if key.startswith("USF_") or key.startswith("DATABASE_"):
            monkeypatch.delenv(key, raising=False)
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    return monkeypatch


def _make_settings() -> Settings:
    # Required fields (database_url) come from the environment at runtime;
    # mypy models them as required constructor args.
    return Settings()  # type: ignore[call-arg]


def test_settings_load_from_env(clean_settings_env: pytest.MonkeyPatch) -> None:
    clean_settings_env.setenv("DATABASE_URL", "postgresql+psycopg://u:p@h/db")
    clean_settings_env.setenv("USF_ACTOR", "tester")
    clean_settings_env.setenv("LOG_LEVEL", "DEBUG")
    settings = _make_settings()
    assert settings.database_url == "postgresql+psycopg://u:p@h/db"
    assert settings.usf_actor == "tester"
    assert settings.log_level == "DEBUG"


def test_settings_defaults(clean_settings_env: pytest.MonkeyPatch) -> None:
    clean_settings_env.setenv("DATABASE_URL", "postgresql+psycopg://u:p@h/db")
    settings = _make_settings()
    assert settings.usf_actor is None
    assert settings.log_level == "INFO"


def test_settings_missing_database_url_raises(clean_settings_env: pytest.MonkeyPatch) -> None:
    clean_settings_env.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        _make_settings()


def test_get_settings_cached(clean_settings_env: pytest.MonkeyPatch) -> None:
    clean_settings_env.setenv("DATABASE_URL", "postgresql+psycopg://u:p@h/db")
    get_settings.cache_clear()
    try:
        first = get_settings()
        second = get_settings()
        assert first is second
        assert isinstance(first, Settings)
    finally:
        get_settings.cache_clear()
