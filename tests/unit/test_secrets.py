"""Slice 1 unit tests — secrets provider."""

from __future__ import annotations

import os

import pytest

from usf.secrets.provider import EnvSecretsProvider, Secret


@pytest.fixture
def clean_secret_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Remove USF_/DATABASE_ env vars so tests are hermetic."""
    for key in list(os.environ):
        if key.startswith("USF_") or key.startswith("DATABASE_"):
            monkeypatch.delenv(key, raising=False)
    return monkeypatch


def test_secret_reveal() -> None:
    assert Secret("hunter2").reveal() == "hunter2"


def test_secret_redacted() -> None:
    secret = Secret("hunter2")
    assert repr(secret) == "<redacted>"
    assert str(secret) == "<redacted>"
    assert "hunter2" not in repr(secret)
    assert "hunter2" not in str(secret)


def test_env_provider_reads_env(clean_secret_env: pytest.MonkeyPatch) -> None:
    clean_secret_env.setenv("USF_UNIT_TEST_SECRET", "supersecret123")
    secret = EnvSecretsProvider().get("USF_UNIT_TEST_SECRET")
    assert secret.reveal() == "supersecret123"


def test_env_provider_missing_raises_key_with_ref_name(
    clean_secret_env: pytest.MonkeyPatch,
) -> None:
    clean_secret_env.delenv("USF_UNIT_TEST_MISSING", raising=False)
    with pytest.raises(KeyError) as excinfo:
        EnvSecretsProvider().get("USF_UNIT_TEST_MISSING")
    assert "USF_UNIT_TEST_MISSING" in str(excinfo.value)
