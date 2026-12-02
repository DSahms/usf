"""Slice 3 acceptance tests — events, outbox, idempotency."""
from __future__ import annotations
from datetime import datetime, timezone
from uuid import uuid4
import pytest
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from .conftest import database_url as _unused  # noqa: F401

def _make_event(project_id, event_type="project.created", **overrides):
    from usf.storage.models import Event
    defaults = dict(
        event_id=uuid4(), project_id=project_id, event_type=event_type,
        event_version=1, correlation_id=uuid4(), causation_id=None,
        actor="test", workflow_execution_id=None, config_versions=None,
        payload={"k": "v"}, created_at=datetime.now(timezone.utc),
    )
    defaults.update(overrides)
    return Event(**defaults)

def _new_project(session: Session, name: str = "p"):
    from usf.storage.repositories.projects import create
    p = create(session, name=name, phase="intake")
    session.commit()
    return p

def test_1_event_and_state_commit_together(session: Session, clean_tables: None) -> None:
    from usf.services.event_writer import PgEventWriter
    p = _new_project(session)
    writer = PgEventWriter(scoped_project_id=p.id)
    evt = _make_event(p.id, event_type="project.state_changed")
    writer.write(session, evt); session.commit()
    found = session.execute(text("SELECT event_id FROM events WHERE event_id = :id"), {"id": evt.event_id}).scalar()
    assert found == evt.event_id

def test_2_rollback_loses_event(session: Session, clean_tables: None) -> None:
    from usf.services.event_writer import PgEventWriter
    p = _new_project(session)
    writer = PgEventWriter(scoped_project_id=p.id)
    evt = _make_event(p.id)
    writer.write(session, evt); session.rollback()
    found = session.execute(text("SELECT count(*) FROM events WHERE event_id = :id"), {"id": evt.event_id}).scalar()
    assert found == 0

def test_3_mandatory_fields_non_null(session: Session, clean_tables: None) -> None:
    from usf.services.event_writer import PgEventWriter
    p = _new_project(session)
    writer = PgEventWriter(scoped_project_id=p.id)
    evt = _make_event(p.id); writer.write(session, evt); session.commit()
    row = session.execute(
        text("SELECT event_id, project_id, event_type, event_version, correlation_id, actor, payload, created_at FROM events WHERE event_id = :id"),
        {"id": evt.event_id},
    ).one()
    for name, val in zip(row._fields, row):
        assert val is not None, f"mandatory field {name} is null"
    cols = {c["name"]: c for c in inspect(session.get_bind()).get_columns("events")}
    for req in ("event_id", "project_id", "event_type", "event_version", "correlation_id", "actor", "payload", "created_at"):
        assert cols[req]["nullable"] is False, f"{req} must be NOT NULL"

def test_4_outbox_written_in_same_txn(session: Session, clean_tables: None) -> None:
    from usf.services.event_writer import PgEventWriter
    p = _new_project(session)
    writer = PgEventWriter(scoped_project_id=p.id)
    evt = _make_event(p.id); writer.write(session, evt); session.commit()
    n = session.execute(text("SELECT count(*) FROM outbox WHERE event_id = :id"), {"id": evt.event_id}).scalar()
    assert n == 1

def test_5_cross_project_event_denied(session: Session, clean_tables: None) -> None:
    from usf.services.event_writer import PgEventWriter, CrossProjectViolation
    p_a = _new_project(session, "a"); p_b = _new_project(session, "b")
    writer = PgEventWriter(scoped_project_id=p_a.id)
    evt = _make_event(p_b.id)
    with pytest.raises(CrossProjectViolation):
        writer.write(session, evt)

def test_6_partitioning_monthly_and_default(session: Session, clean_tables: None) -> None:
    from usf.services.event_writer import PgEventWriter
    p = _new_project(session)
    writer = PgEventWriter(scoped_project_id=p.id)
    now_evt = _make_event(p.id, event_type="now")
    old_evt = _make_event(p.id, event_type="old", created_at=datetime(1900, 1, 1, tzinfo=timezone.utc))
    writer.write(session, now_evt); writer.write(session, old_evt); session.commit()
    p_now = session.execute(text("SELECT tableoid::regclass::text FROM events WHERE event_id = :id"), {"id": now_evt.event_id}).scalar()
    p_old = session.execute(text("SELECT tableoid::regclass::text FROM events WHERE event_id = :id"), {"id": old_evt.event_id}).scalar()
    assert p_now and p_old
    assert "default" in p_old.lower(), f"old not in default: {p_old}"
    assert "default" not in p_now.lower(), f"now in default: {p_now}"

def test_7_idempotency_returns_persisted(session: Session, clean_tables: None) -> None:
    from usf.services.idempotency import get_or_execute, key_hash
    p = _new_project(session); calls = []
    def fn(): calls.append(1); return "result"
    k = key_hash(p.id, "op", "nat")
    r1 = get_or_execute(session, k, p.id, "op", "nat", fn); session.commit()
    r2 = get_or_execute(session, k, p.id, "op", "nat", fn); session.commit()
    assert r1 == "result" and r2 == "result" and len(calls) == 1

def test_8_idempotency_scope_per_project(session: Session, clean_tables: None) -> None:
    from usf.services.idempotency import get_or_execute, key_hash
    p_a = _new_project(session, "a"); p_b = _new_project(session, "b"); calls = []
    def fn(): calls.append(1); return "r"
    get_or_execute(session, key_hash(p_a.id, "op", "nat"), p_a.id, "op", "nat", fn)
    get_or_execute(session, key_hash(p_b.id, "op", "nat"), p_b.id, "op", "nat", fn)
    session.commit()
    assert len(calls) == 2