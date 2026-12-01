"""Fixtures for slice 1 acceptance tests."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def clean_usf_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    for k in list(os.environ):
        if k.startswith("USF_") or k.startswith("DATABASE_"):
            monkeypatch.delenv(k, raising=False)
    return monkeypatch


@pytest.fixture
def run_cli():
    def _run(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "usf.cli", *args],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
        )
    return _run
