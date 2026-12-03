"""Fixtures for slice 11a-c (Ruling 20, amended Ruling 21). Same DB pattern as accept-10."""
from __future__ import annotations

import os
import subprocess
import sys
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

# Ruling 21: put this directory on sys.path so `from helpers11 import ...`
# in test files resolves under any pytest import mode.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.fail("DATABASE_URL must be set for accept-11")
    return url


@pytest.fixture(scope="session")
def engine(database_url: str) -> Engine:
    return create_engine(database_url, future=True)


@pytest.fixture(scope="session", autouse=True)
def migrated_db(database_url: str) -> None:
    env = os.environ.copy(); env["DATABASE_URL"] = database_url
    r = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=REPO_ROOT, env=env, capture_output=True, text=True,
    )
    assert r.returncode == 0, f"alembic upgrade head failed:\n{r.stderr}"


@pytest.fixture
def session(engine: Engine):
    with Session(engine) as s:
        yield s
        s.rollback()


@pytest.fixture
def ns() -> SimpleNamespace:
    from usf.domain import errors
    from usf.executor import Invocation, ExecutionResult, executor as executor_mod
    from usf.gateway import fakes, protocol
    from usf.services import agents, cells, cost
    from usf.services.artifacts import PgArtifactStore
    from usf.storage.repositories import artifacts as artifact_repo
    from usf.storage.repositories import projects as projects_repo
    return SimpleNamespace(
        errors=errors, Invocation=Invocation, ExecutionResult=ExecutionResult,
        ex=executor_mod, fakes=fakes, proto=protocol,
        agents=agents, cells=cells, cost=cost, Artifacts=PgArtifactStore,
        artifact_repo=artifact_repo, projects=projects_repo,
    )


@pytest.fixture
def world(ns, session):
    from helpers11 import agent_cfg, cell_cfg, new_name
    proj = ns.projects.create(session, name=new_name("proj"), phase="production")
    a_name, c_name = new_name("agent"), new_name("cell")
    ns.agents.create_agent(session, a_name, agent_cfg(ns), "approver")
    ns.cells.create_cell(session, c_name, cell_cfg(ns, a_name), "approver")
    inp_bytes = b'{"brief":"hello"}'
    inp = ns.Artifacts().register(
        session, project_id=proj.id, type="test.input",
        schema_version="1.0.0", content=inp_bytes,
        parents=[], creator="approver",
    )
    session.flush()
    yield SimpleNamespace(
        project=proj, agent=a_name, cell=c_name,
        input=inp, input_bytes=inp_bytes,
    )