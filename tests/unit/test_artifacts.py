"""Slice 6 unit tests — artifact registry against live remote PostgreSQL."""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from usf.services.artifacts import (
    ArtifactView,
    ArtifactWithContent,
    CrossProjectViolation,
    PgArtifactStore,
)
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
    assert url, "DATABASE_URL must be set for test_artifacts"
    eng = create_engine(url, future=True)
    try:
        yield eng
    finally:
        eng.dispose()


@pytest.fixture
def cas_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("cas-artifacts")
    os.environ["USF_CAS_ROOT"] = str(root)
    return root


@pytest.fixture
def session(engine: Engine, cas_root: Path) -> Iterator[tuple[Session, LocalCasStore]]:
    store_cas = LocalCasStore(cas_root)
    with Session(engine) as session:
        session.execute(text("DELETE FROM artifact_parents"))
        session.execute(text("DELETE FROM artifacts"))
        session.execute(text("DELETE FROM outbox"))
        session.execute(text("DELETE FROM events"))
        session.execute(text("DELETE FROM idempotency_keys"))
        session.execute(text("DELETE FROM workflow_executions"))
        session.execute(text("DELETE FROM projects"))
        session.commit()
        yield session, store_cas
        session.rollback()
        session.execute(text("DELETE FROM artifact_parents"))
        session.execute(text("DELETE FROM artifacts"))
        session.execute(text("DELETE FROM outbox"))
        session.execute(text("DELETE FROM events"))
        session.execute(text("DELETE FROM idempotency_keys"))
        session.execute(text("DELETE FROM workflow_executions"))
        session.execute(text("DELETE FROM projects"))
        session.commit()


def _register(
    session: Session,
    store: PgArtifactStore,
    project_id: uuid.UUID,
    type: str = "brief",
    content: bytes = b"body",
    parents: list[uuid.UUID] | None = None,
) -> ArtifactView:
    return store.register(
        session,
        project_id=project_id,
        type=type,
        schema_version="v1",
        content=content,
        parents=parents or [],
        creator="tester",
    )


def test_register_assigns_sequential_versions(
    session: tuple[Session, LocalCasStore],
) -> None:
    s, cas = session
    store = PgArtifactStore(cas)
    project = create_project(s, name="p", phase="intake")
    s.commit()
    first = _register(s, store, project.id)
    second = _register(s, store, project.id, content=b"v2")
    s.commit()
    assert (first.version, second.version) == (1, 2)
    assert first.storage_ref == f"{first.content_hash[:2]}/{first.content_hash}"
    assert isinstance(first, ArtifactView)


def test_read_returns_verified_content(session: tuple[Session, LocalCasStore]) -> None:
    s, cas = session
    store = PgArtifactStore(cas)
    project = create_project(s, name="p", phase="intake")
    s.commit()
    view = _register(s, store, project.id, content=b"payload")
    s.commit()
    full = store.read(s, view.artifact_id)
    assert isinstance(full, ArtifactWithContent)
    assert full.content == b"payload"
    assert full.artifact_id == view.artifact_id


def test_read_missing_raises_value_error(session: tuple[Session, LocalCasStore]) -> None:
    s, cas = session
    store = PgArtifactStore(cas)
    with pytest.raises(ValueError, match="artifact not found"):
        store.read(s, uuid.uuid4())


def test_read_scoped_enforces_project(session: tuple[Session, LocalCasStore]) -> None:
    s, cas = session
    store = PgArtifactStore(cas)
    project_a = create_project(s, name="a", phase="intake")
    project_b = create_project(s, name="b", phase="intake")
    s.commit()
    view = _register(s, store, project_a.id, content=b"secret")
    s.commit()
    with pytest.raises(CrossProjectViolation):
        store.read_scoped(s, view.artifact_id, scoped_project_id=project_b.id)
    assert CrossProjectViolation.code == "cross_project_denied"
    same = store.read_scoped(s, view.artifact_id, scoped_project_id=project_a.id)
    assert same.content == b"secret"


def test_approve_marks_status(session: tuple[Session, LocalCasStore]) -> None:
    s, cas = session
    store = PgArtifactStore(cas)
    project = create_project(s, name="p", phase="intake")
    s.commit()
    view = _register(s, store, project.id)
    s.commit()
    assert view.approval_status == "pending"
    approved = store.approve(s, view.artifact_id, actor_id="admin")
    s.commit()
    assert approved.approval_status == "approved"


def test_parents_and_children(session: tuple[Session, LocalCasStore]) -> None:
    s, cas = session
    store = PgArtifactStore(cas)
    project = create_project(s, name="p", phase="intake")
    s.commit()
    parent = _register(s, store, project.id, content=b"root")
    child = _register(s, store, project.id, content=b"leaf", parents=[parent.artifact_id])
    s.commit()
    assert store.get_parents(s, child.artifact_id) == [parent.artifact_id]
    assert child.artifact_id in store.get_children(s, parent.artifact_id)
    assert store.get_parents(s, parent.artifact_id) == []
