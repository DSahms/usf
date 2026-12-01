"""Slice 1 unit tests — structured JSON logging."""

from __future__ import annotations

import json
import logging
import os

import pytest

from usf.correlation import bind, new_correlation_id
from usf.logging import configure_logging


@pytest.fixture
def clean_log_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Remove USF_/DATABASE_/LOG_LEVEL env vars so tests are hermetic."""
    for key in list(os.environ):
        if key.startswith("USF_") or key.startswith("DATABASE_"):
            monkeypatch.delenv(key, raising=False)
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    return monkeypatch


def _entries(capsys: pytest.CaptureFixture[str]) -> list[dict[str, object]]:
    captured = capsys.readouterr()
    combined = (captured.out or "") + (captured.err or "")
    lines = [line.strip() for line in combined.split("\n") if line.strip()]
    return [json.loads(line) for line in lines]


def test_log_lines_are_json_with_required_fields(
    capsys: pytest.CaptureFixture[str], clean_log_env: pytest.MonkeyPatch
) -> None:
    configure_logging("INFO")
    logging.getLogger("test").info("hello")
    entries = _entries(capsys)
    assert entries, "no log output captured"
    required = ("ts", "level", "logger", "msg", "correlation_id", "project_id", "event_id")
    for entry in entries:
        for key in required:
            assert key in entry, f"missing log field {key!r} in {entry!r}"


def test_log_line_goes_to_stderr(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO")
    logging.getLogger("test.stderr").warning("to stderr")
    captured = capsys.readouterr()
    assert captured.err.strip(), "expected log output on stderr"
    entry = json.loads(captured.err.strip().split("\n")[0])
    assert entry["msg"] == "to stderr"
    assert entry["level"] == "WARNING"


def test_log_carries_bound_correlation_id(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO")
    cid = new_correlation_id()
    with bind(cid):
        logging.getLogger("test.cid").info("bound")
    entries = _entries(capsys)
    assert entries, "no log output captured"
    assert all(entry["correlation_id"] == cid for entry in entries)


def test_unbound_correlation_id_is_null(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO")
    logging.getLogger("test.nocid").info("unbound")
    entries = _entries(capsys)
    assert entries, "no log output captured"
    assert all(entry["correlation_id"] is None for entry in entries)


def test_secret_value_never_in_logs(
    clean_log_env: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    clean_log_env.setenv("USF_UNIT_TEST_SECRET", "supersecret123")
    from usf.secrets.provider import EnvSecretsProvider

    configure_logging("DEBUG")
    secret = EnvSecretsProvider().get("USF_UNIT_TEST_SECRET")
    logging.getLogger("test").info("secret is %s", secret)
    captured = capsys.readouterr()
    assert "supersecret123" not in captured.out
    assert "supersecret123" not in captured.err
