"""Slice 1 acceptance tests — settings, secrets, logging, CLI, correlation ID."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from click.testing import CliRunner

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_1_cli_help_runs() -> None:
    from usf.cli.main import app
    result = CliRunner().invoke(app, ["--help"])
    assert result.exit_code == 0, result.output
    assert "usage" in result.output.lower()


def test_2_settings_load_from_env(clean_usf_env: pytest.MonkeyPatch) -> None:
    clean_usf_env.setenv("DATABASE_URL", "postgresql+psycopg://u:p@h/db")
    clean_usf_env.setenv("USF_ACTOR", "tester")
    clean_usf_env.setenv("LOG_LEVEL", "DEBUG")
    from usf.settings import Settings
    s = Settings()
    assert s.database_url == "postgresql+psycopg://u:p@h/db"
    assert s.usf_actor == "tester"
    assert s.log_level == "DEBUG"


def test_3_settings_missing_required_field_raises(clean_usf_env: pytest.MonkeyPatch) -> None:
    from pydantic import ValidationError
    from usf.settings import Settings
    clean_usf_env.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        Settings()


def test_4_secret_redacted(clean_usf_env: pytest.MonkeyPatch) -> None:
    clean_usf_env.setenv("USF_SECRET_TEST", "supersecret123")
    from usf.secrets.provider import EnvSecretsProvider
    secret = EnvSecretsProvider().get("USF_SECRET_TEST")
    assert secret.reveal() == "supersecret123"
    assert "supersecret123" not in repr(secret)
    assert "supersecret123" not in str(secret)


def test_5_secret_never_in_logs(
    clean_usf_env: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import logging

    clean_usf_env.setenv("USF_SECRET_TEST", "supersecret123")
    from usf.logging import configure_logging
    from usf.secrets.provider import EnvSecretsProvider

    configure_logging("DEBUG")
    secret = EnvSecretsProvider().get("USF_SECRET_TEST")
    logging.getLogger("test").info("secret is %s", secret)
    captured = capsys.readouterr()
    assert "supersecret123" not in captured.out
    assert "supersecret123" not in captured.err


def test_6_logs_parse_as_json(capsys: pytest.CaptureFixture[str]) -> None:
    import logging

    from usf.logging import configure_logging

    configure_logging("INFO")
    logging.getLogger("test").info("hello")
    captured = capsys.readouterr()
    combined = (captured.out or "") + (captured.err or "")
    lines = [ln.strip() for ln in combined.split("\n") if ln.strip()]
    assert lines, "no log output captured"
    for line in lines:
        try:
            data = json.loads(line)
        except json.JSONDecodeError as e:
            pytest.fail(f"non-JSON log line: {line!r} ({e})")
        for key in ("ts", "level", "msg", "correlation_id"):
            assert key in data, f"missing log field {key!r} in {line!r}"


def _cids_from_output(out: str) -> set[str]:
    cids: set[str] = set()
    for line in (out or "").split("\n"):
        line = line.strip()
        if not line:
            continue
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            continue
        cid = data.get("correlation_id")
        if cid:
            cids.add(cid)
    return cids


def test_7_correlation_id_threaded() -> None:
    def run_version() -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "usf.cli", "version"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
        )

    r1 = run_version()
    r2 = run_version()
    assert r1.returncode == 0, r1.stderr
    assert r2.returncode == 0, r2.stderr
    cids1 = _cids_from_output((r1.stdout or "") + (r1.stderr or ""))
    cids2 = _cids_from_output((r2.stdout or "") + (r2.stderr or ""))
    assert cids1, "no correlation ID in run 1 logs"
    assert cids2, "no correlation ID in run 2 logs"
    assert cids1 != cids2, "correlation IDs identical across two runs"
