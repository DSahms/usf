"""Fixtures for slice 7.5 acceptance tests."""
from __future__ import annotations
import os, subprocess, sys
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
        pytest.fail("DATABASE_URL must be set for accept-07-5")
    return url


@pytest.fixture(scope="session")
def engine(database_url: str) -> Engine:
    return create_engine(database_url, future=True)


@pytest.fixture(scope="session", autouse=True)
def migrated_db(database_url: str) -> None:
    env = os.environ.copy()
    env["DATABASE_URL"] = database_url
    r = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=REPO_ROOT, env=env, capture_output=True, text=True,
    )
    assert r.returncode == 0, f"alembic upgrade head failed:\n{r.stderr}"


@pytest.fixture(scope="session")
def cas_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("cas-7-5")
    os.environ["USF_CAS_ROOT"] = str(root)
    return root


@pytest.fixture
def session(engine: Engine, cas_root: Path):
    with Session(engine) as s:
        yield s
        s.rollback()


@pytest.fixture
def clean_state(session: Session):
    session.execute(text("DELETE FROM outbox"))
    session.execute(text("DELETE FROM events"))
    session.execute(text("DELETE FROM artifact_parents"))
    session.execute(text("DELETE FROM artifacts"))
    session.execute(text("DELETE FROM workflow_executions"))
    session.execute(text("DELETE FROM idempotency_keys"))
    session.execute(text("DELETE FROM projects"))
    session.commit()
    yield