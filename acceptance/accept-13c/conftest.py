"""Fixtures for slice 13c (Ruling 28)."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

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
        pytest.fail("DATABASE_URL must be set for accept-13c")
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
    from usf.services import agents, cells, cost, seed, workflow_engine
    from usf.services.artifacts import PgArtifactStore
    from usf.storage.repositories import artifacts as artifact_repo
    from usf.storage.repositories import projects as projects_repo
    return SimpleNamespace(
        errors=errors, Invocation=Invocation, ExecutionResult=ExecutionResult,
        ex=executor_mod, fakes=fakes, proto=protocol,
        agents=agents, cells=cells, cost=cost, seed=seed, wf=workflow_engine,
        Artifacts=PgArtifactStore,
        artifact_repo=artifact_repo, projects=projects_repo,
    )


@pytest.fixture
def analyst_world(ns, session):
    from helpers13c import brief_bytes, load_seed, new_name
    doc = load_seed()
    ns.seed.seed_registry(session, doc, "approver")
    session.flush()
    proj = ns.projects.create(session, name=new_name("proj"), phase="analysis")
    inp = ns.Artifacts().register(
        session, project_id=proj.id, type="intake", schema_version="1.0.0",
        content=brief_bytes(), parents=[], creator="approver",
    )
    session.flush()
    yield SimpleNamespace(project=proj, input=inp)