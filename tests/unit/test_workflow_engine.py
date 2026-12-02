"""Slice 5 unit tests — workflow engine against live remote PostgreSQL."""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from usf.domain.phases import Phase
from usf.services.workflow_engine import (
    ExecutionSnapshot,
    HistoryEntry,
    PgWorkflowEngine,
    SignalResult,
)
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
    assert url, "DATABASE_URL must be set for test_workflow_engine"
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
        session.execute(text("DELETE FROM workflow_executions"))
        session.execute(text("DELETE FROM projects"))
        session.commit()
        yield session
        session.rollback()
        session.execute(text("DELETE FROM outbox"))
        session.execute(text("DELETE FROM events"))
        session.execute(text("DELETE FROM idempotency_keys"))
        session.execute(text("DELETE FROM workflow_executions"))
        session.execute(text("DELETE FROM projects"))
        session.commit()


def test_start_returns_intake_snapshot(session: Session) -> None:
    project = create_project(session, name="p", phase="intake")
    session.commit()
    engine = PgWorkflowEngine()
    snap = engine.start(session, project.id)
    session.commit()
    assert isinstance(snap, ExecutionSnapshot)
    assert snap.project_id == project.id
    assert snap.current_phase == Phase.INTAKE
    assert snap.status == "running"


def test_signal_failure_is_retryable(session: Session) -> None:
    project = create_project(session, name="p", phase="intake")
    session.commit()
    engine = PgWorkflowEngine()
    snap = engine.start(session, project.id)
    session.commit()
    bad = engine.signal(snap.execution_id, "bogus_signal", {"actor_role": "system"})
    assert bad == SignalResult(
        ok=False,
        current_phase=Phase.INTAKE,
        reason_code="unknown_transition",
        transition_id=None,
    )
    good = engine.signal(
        snap.execution_id,
        "intake_to_analysis",
        {"actor_role": "system", "guard_results": {"intake_artifact_admitted": True}},
    )
    assert good.ok is True
    assert good.current_phase == Phase.ANALYSIS


def test_cancel_rejects_after_cancel(session: Session) -> None:
    project = create_project(session, name="p", phase="intake")
    session.commit()
    engine = PgWorkflowEngine()
    snap = engine.start(session, project.id)
    session.commit()
    engine.cancel(session, snap.execution_id)
    session.commit()
    after = engine.query(session, snap.execution_id)
    assert after.status == "cancelled"
    rejected = engine.signal(
        snap.execution_id, "intake_to_analysis", {"actor_role": "administrator"}
    )
    assert rejected.ok is False


def test_query_missing_raises_value_error(session: Session) -> None:
    engine = PgWorkflowEngine()
    with pytest.raises(ValueError, match="workflow execution not found"):
        engine.query(session, uuid.uuid4())


def test_history_entries_map_events(session: Session) -> None:
    project = create_project(session, name="p", phase="intake")
    session.commit()
    engine = PgWorkflowEngine()
    snap = engine.start(session, project.id)
    session.commit()
    engine.signal(
        snap.execution_id,
        "intake_to_analysis",
        {"actor_role": "system", "guard_results": {"intake_artifact_admitted": True}},
    )
    history = engine.get_history(session, snap.execution_id)
    assert len(history) == 1
    entry = history[0]
    assert isinstance(entry, HistoryEntry)
    assert (entry.from_phase, entry.to_phase) == (Phase.INTAKE, Phase.ANALYSIS)
    assert entry.transition_id == "intake_to_analysis"
