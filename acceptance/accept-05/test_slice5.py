"""Slice 5 acceptance tests — WorkflowEngine protocol + PG reference impl."""
from __future__ import annotations
from uuid import UUID
import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from .conftest import database_url as _u  # noqa: F401


def _new_project(session: Session, name: str = "p"):
    from usf.storage.repositories.projects import create
    p = create(session, name=name, phase="intake")
    session.commit()
    return p


def _engine():
    from usf.services.workflow_engine import PgWorkflowEngine
    return PgWorkflowEngine()


def _advance_to_analysis(engine, exec_id, project_id):
    return engine.signal(
        exec_id,
        "intake_to_analysis",
        {"actor_role": "system", "guard_results": {"intake_artifact_admitted": True}},
    )


def test_1_start_creates_execution_at_intake(session: Session, clean_state: None) -> None:
    from usf.domain.phases import Phase
    engine = _engine()
    p = _new_project(session)
    snap = engine.start(session, p.id)
    session.commit()
    assert isinstance(snap.execution_id, UUID)
    assert snap.project_id == p.id
    assert snap.current_phase == Phase.INTAKE
    assert snap.status == "running"
    n = session.execute(
        text("SELECT count(*) FROM events WHERE event_type = 'execution.started' AND workflow_execution_id = :id"),
        {"id": snap.execution_id},
    ).scalar()
    assert n == 1


def test_2_signal_drives_active_transition(session: Session, clean_state: None) -> None:
    from usf.domain.phases import Phase
    engine = _engine()
    p = _new_project(session)
    snap = engine.start(session, p.id); session.commit()
    result = _advance_to_analysis(engine, snap.execution_id, p.id)
    session.commit()
    assert result.ok is True, f"signal failed: {result.reason_code}"
    assert result.current_phase == Phase.ANALYSIS
    assert result.transition_id == "intake_to_analysis"
    snap2 = engine.query(session, snap.execution_id)
    assert snap2.current_phase == Phase.ANALYSIS


@pytest.mark.parametrize("signal_name,expected_code", [
    ("analysis_to_spec_draft", "invalid_transition"),
    ("nonexistent_signal", "unknown_transition"),
])
def test_3_signal_on_illegal_transition_rejected(
    session: Session, clean_state: None, signal_name: str, expected_code: str
) -> None:
    engine = _engine()
    p = _new_project(session)
    snap = engine.start(session, p.id); session.commit()
    result = engine.signal(snap.execution_id, signal_name, {"actor_role": "administrator"})
    session.rollback()
    assert result.ok is False
    assert result.reason_code == expected_code, f"expected {expected_code}, got {result.reason_code}"
    assert result.current_phase is not None  # unchanged phase still reported


def test_4_duplicate_signal_idempotent(session: Session, clean_state: None) -> None:
    engine = _engine()
    p = _new_project(session)
    snap = engine.start(session, p.id); session.commit()

    r1 = _advance_to_analysis(engine, snap.execution_id, p.id); session.commit()
    assert r1.ok is True

    n_before = session.execute(
        text("SELECT count(*) FROM events WHERE event_type = 'workflow.transitioned' AND workflow_execution_id = :id"),
        {"id": snap.execution_id},
    ).scalar()
    assert n_before == 1

    r2 = _advance_to_analysis(engine, snap.execution_id, p.id); session.commit()
    assert r2.ok is True
    assert r2.current_phase == r1.current_phase

    n_after = session.execute(
        text("SELECT count(*) FROM events WHERE event_type = 'workflow.transitioned' AND workflow_execution_id = :id"),
        {"id": snap.execution_id},
    ).scalar()
    assert n_after == 1, f"duplicate signal emitted extra event: {n_after}"


def test_5_query_returns_current_phase(session: Session, clean_state: None) -> None:
    from usf.domain.phases import Phase
    engine = _engine()
    p = _new_project(session)
    snap = engine.start(session, p.id); session.commit()
    assert engine.query(session, snap.execution_id).current_phase == Phase.INTAKE
    _advance_to_analysis(engine, snap.execution_id, p.id); session.commit()
    assert engine.query(session, snap.execution_id).current_phase == Phase.ANALYSIS


def test_6_cancel_terminal(session: Session, clean_state: None) -> None:
    from usf.domain.phases import Phase
    engine = _engine()
    p = _new_project(session)
    snap = engine.start(session, p.id); session.commit()
    _advance_to_analysis(engine, snap.execution_id, p.id); session.commit()

    engine.cancel(session, snap.execution_id); session.commit()
    snap_after = engine.query(session, snap.execution_id)
    assert snap_after.current_phase == Phase.CANCELLED
    assert snap_after.status == "cancelled"

    result = engine.signal(snap.execution_id, "intake_to_analysis",
                           {"actor_role": "system", "guard_results": {"intake_artifact_admitted": True}})
    session.rollback()
    assert result.ok is False, "signal after cancel should fail"


def test_7_get_history_ordered(session: Session, clean_state: None) -> None:
    from usf.domain.phases import Phase
    engine = _engine()
    p = _new_project(session)
    snap = engine.start(session, p.id); session.commit()
    _advance_to_analysis(engine, snap.execution_id, p.id); session.commit()

    history = engine.get_history(session, snap.execution_id)
    assert len(history) == 1
    entry = history[0]
    assert entry.from_phase == Phase.INTAKE
    assert entry.to_phase == Phase.ANALYSIS
    assert entry.transition_id == "intake_to_analysis"


def test_8_state_reconstructable_from_tables(session: Session, clean_state: None) -> None:
    from usf.domain.phases import Phase
    engine = _engine()
    p = _new_project(session)
    snap = engine.start(session, p.id); session.commit()
    _advance_to_analysis(engine, snap.execution_id, p.id); session.commit()

    row = session.execute(
        text("SELECT current_phase, status FROM workflow_executions WHERE execution_id = :id"),
        {"id": snap.execution_id},
    ).one()
    assert row.current_phase == "analysis"
    assert row.status == "running"

    snap_query = engine.query(session, snap.execution_id)
    assert snap_query.current_phase == Phase.ANALYSIS

    history = engine.get_history(session, snap.execution_id)
    assert history[-1].to_phase == snap_query.current_phase