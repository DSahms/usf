"""Slice 6 unit tests — ADR 0012 recovery: orphan blobs, no dangling records."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from usf.services.artifacts import PgArtifactStore
from usf.storage.cas import LocalCasStore
from usf.storage.repositories.projects import create as create_project


def _load_env_local() -> None:
    path = Path(".env.local")
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


@pytest.fixture(scope="module")
def engine() -> Iterator[Engine]:
    _load_env_local()
    url = os.environ.get("DATABASE_URL")
    assert url, "DATABASE_URL must be set for test_artifact_recovery"
    eng = create_engine(url, future=True)
    try:
        yield eng
    finally:
        eng.dispose()


@pytest.fixture
def cas_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("cas-recovery")
    os.environ["USF_CAS_ROOT"] = str(root)
    return root


@pytest.fixture
def session(engine: Engine, cas_root: Path) -> Iterator[tuple[Session, LocalCasStore]]:
    cas = LocalCasStore(cas_root)
    with Session(engine) as session:
        session.execute(text("DELETE FROM artifact_parents"))
        session.execute(text("DELETE FROM artifacts"))
        session.execute(text("DELETE FROM outbox"))
        session.execute(text("DELETE FROM events"))
        session.execute(text("DELETE FROM idempotency_keys"))
        session.execute(text("DELETE FROM workflow_executions"))
        session.execute(text("DELETE FROM projects"))
        session.commit()
        yield session, cas
        session.rollback()
        session.execute(text("DELETE FROM artifact_parents"))
        session.execute(text("DELETE FROM artifacts"))
        session.execute(text("DELETE FROM outbox"))
        session.execute(text("DELETE FROM events"))
        session.execute(text("DELETE FROM idempotency_keys"))
        session.execute(text("DELETE FROM workflow_executions"))
        session.execute(text("DELETE FROM projects"))
        session.commit()


def test_rollback_leaves_orphan_blob_without_record(
    session: tuple[Session, LocalCasStore],
) -> None:
    s, cas = session
    store = PgArtifactStore(cas)
    project = create_project(s, name="p", phase="intake")
    s.commit()
    view = store.register(
        s,
        project_id=project.id,
        type="brief",
        schema_version="v1",
        content=b"crash-before-commit",
        parents=[],
        creator="t",
    )
    s.rollback()
    rows = s.execute(text("SELECT count(*) FROM artifacts")).scalar()
    assert rows == 0
    assert cas.exists(view.content_hash) is True
    assert view.content_hash in store.list_orphans(s, scoped_project_id=project.id)


def test_committed_record_always_has_blob(
    session: tuple[Session, LocalCasStore],
) -> None:
    s, cas = session
    store = PgArtifactStore(cas)
    project = create_project(s, name="p", phase="intake")
    s.commit()
    view = store.register(
        s,
        project_id=project.id,
        type="brief",
        schema_version="v1",
        content=b"durable",
        parents=[],
        creator="t",
    )
    s.commit()
    # ADR 0012 invariant: no DB record without its blob.
    assert cas.exists(view.content_hash) is True
    assert view.content_hash not in store.list_orphans(s, scoped_project_id=project.id)
    assert store.read(s, view.artifact_id).content == b"durable"
