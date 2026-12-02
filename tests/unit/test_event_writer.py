"""Slice 3 unit tests — event writer against live remote PostgreSQL."""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from uuid6 import uuid7

from usf.services.event_writer import CrossProjectViolation, PgEventWriter
from usf.storage.models import Event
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
    assert url, "DATABASE_URL must be set for test_event_writer"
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


def _event(project_id: uuid.UUID) -> Event:
    return Event(
        event_id=uuid7(),
        project_id=project_id,
        event_type="project.created",
        event_version=1,
        correlation_id=uuid.uuid4(),
        causation_id=None,
        actor="test",
        workflow_execution_id=None,
        config_versions=None,
        payload={"k": "v"},
        created_at=datetime.now(UTC),
    )


def test_write_persists_event_and_outbox(session: Session) -> None:
    project = create_project(session, name="p", phase="intake")
    session.commit()
    writer = PgEventWriter(scoped_project_id=project.id)
    event = _event(project.id)
    writer.write(session, event)
    session.commit()
    rows = session.execute(
        text("SELECT count(*) FROM outbox WHERE event_id = :id"), {"id": event.event_id}
    ).scalar()
    assert rows == 1


def test_cross_project_write_denied(session: Session) -> None:
    project = create_project(session, name="p", phase="intake")
    session.commit()
    writer = PgEventWriter(scoped_project_id=project.id)
    other = _event(uuid.uuid4())
    with pytest.raises(CrossProjectViolation):
        writer.write(session, other)
    assert CrossProjectViolation.code == "cross_project_denied"
