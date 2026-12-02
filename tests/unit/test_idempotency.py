"""Slice 3 unit tests — idempotency helper against live remote PostgreSQL."""

from __future__ import annotations

import hashlib
import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from usf.services.idempotency import get_or_execute, key_hash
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
    assert url, "DATABASE_URL must be set for test_idempotency"
    eng = create_engine(url, future=True)
    try:
        yield eng
    finally:
        eng.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with Session(engine) as session:
        session.execute(text("DELETE FROM outbox"))
        session.execute(text("DELETE FROM events"))
        session.execute(text("DELETE FROM idempotency_keys"))
        session.execute(text("DELETE FROM projects"))
        session.commit()
        yield session
        session.rollback()
        session.execute(text("DELETE FROM outbox"))
        session.execute(text("DELETE FROM events"))
        session.execute(text("DELETE FROM idempotency_keys"))
        session.execute(text("DELETE FROM projects"))
        session.commit()


def test_key_hash_is_sha256_hex(session: Session) -> None:
    project = create_project(session, name="p", phase="intake")
    session.commit()
    expected = hashlib.sha256(f"{project.id}opnat".encode()).hexdigest()
    assert key_hash(project.id, "op", "nat") == expected


def test_get_or_execute_runs_once(session: Session) -> None:
    project = create_project(session, name="p", phase="intake")
    session.commit()
    calls: list[int] = []

    def fn() -> str:
        calls.append(1)
        return "result"

    key = key_hash(project.id, "op", "nat")
    first = get_or_execute(session, key, project.id, "op", "nat", fn)
    session.commit()
    second = get_or_execute(session, key, project.id, "op", "nat", fn)
    session.commit()
    assert first == "result"
    assert second == "result"
    assert calls == [1]


def test_same_key_different_projects_runs_twice(session: Session) -> None:
    project_a = create_project(session, name="a", phase="intake")
    project_b = create_project(session, name="b", phase="intake")
    session.commit()
    calls: list[int] = []

    def fn() -> str:
        calls.append(1)
        return "r"

    get_or_execute(session, key_hash(project_a.id, "op", "nat"), project_a.id, "op", "nat", fn)
    get_or_execute(session, key_hash(project_b.id, "op", "nat"), project_b.id, "op", "nat", fn)
    session.commit()
    assert calls == [1, 1]
