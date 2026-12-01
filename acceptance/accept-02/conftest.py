"""Fixtures for slice 2 acceptance tests.

Reads DATABASE_URL from environment. The frozen tests hardcode nothing;
whatever connection string the environment provides is used.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.fail("DATABASE_URL must be set for accept-02")
    return url


@pytest.fixture(scope="session")
def engine(database_url: str) -> Engine:
    return create_engine(database_url, future=True)


@pytest.fixture(scope="session", autouse=True)
def migrated_db(database_url: str) -> None:
    """Ensure schema is at head before any test runs."""
    result = _alembic("upgrade", "head", database_url=database_url)
    assert result.returncode == 0, f"alembic upgrade head failed:\n{result.stderr}"


@pytest.fixture
def session(engine: Engine):
    with Session(engine) as s:
        yield s
        s.rollback()


@pytest.fixture
def clean_projects(session: Session):
    """Truncate projects before and after each test."""
    session.execute(text("DELETE FROM projects"))
    session.commit()
    yield
    session.execute(text("DELETE FROM projects"))
    session.commit()


def _alembic(cmd: str, *args: str, database_url: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["DATABASE_URL"] = database_url
    return subprocess.run(
        [sys.executable, "-m", "alembic", cmd, *args],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
    )