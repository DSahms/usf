"""Slice 2 unit tests — projects repository against live remote PostgreSQL."""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from usf.storage.models import Base
from usf.storage.repositories.projects import create, get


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
    assert url, "DATABASE_URL must be set for test_projects_repo"
    eng = create_engine(url, future=True)
    Base.metadata.create_all(eng, checkfirst=True)
    try:
        yield eng
    finally:
        eng.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with Session(engine) as session:
        session.execute(text("DELETE FROM projects"))
        session.commit()
        yield session
        session.rollback()
        session.execute(text("DELETE FROM projects"))
        session.commit()


def test_create_persists_and_returns_uuid7(session: Session) -> None:
    project = create(session, name="acme", phase="intake")
    session.commit()
    assert isinstance(project.id, uuid.UUID)
    assert project.id.version == 7
    session.expire_all()
    reread = get(session, project.id)
    assert reread is not None
    assert reread.name == "acme"
    assert reread.phase == "intake"


def test_get_missing_returns_none(session: Session) -> None:
    assert get(session, uuid.uuid4()) is None
