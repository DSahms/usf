"""Frozen isolation sweep invariants I1-I10 (Ruling 32)."""
from __future__ import annotations

import os
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import text
from uuid6 import uuid7

from helpers15 import (
    EchoGateway, make_intake_artifact, make_invocation, make_project,
    new_name, price_table, setup_executable_world, two_worlds,
)


def test_i1_read_scoped_cross_project_denied(ns, session):
    from usf.services.artifacts import CrossProjectViolation
    w = two_worlds(ns, session)
    with pytest.raises(CrossProjectViolation):
        ns.Artifacts().read_scoped(session, w.a1.artifact_id, w.p2.id)
    with pytest.raises(CrossProjectViolation):
        ns.Artifacts().read_scoped(session, w.a2.artifact_id, w.p1.id)


def test_i2_event_writer_cross_project_denied(ns, session):
    from usf.services.event_writer import CrossProjectViolation, PgEventWriter
    from usf.storage.models import Event
    w = two_worlds(ns, session)
    writer = PgEventWriter(scoped_project_id=w.p1.id)
    with pytest.raises(CrossProjectViolation):
        writer.write(session, Event(
            event_id=uuid7(), project_id=w.p2.id, event_type="test.x",
            event_version=1, correlation_id=uuid.uuid4(), causation_id=None,
            actor="tester", workflow_execution_id=None,
            config_versions=None, payload={}, created_at=datetime.now(UTC),
        ))


def test_i3_same_content_two_projects_distinct_artifacts(ns, session):
    p1 = make_project(ns, session)
    p2 = make_project(ns, session)
    content = b"identical content payload for isolation"
    a1 = make_intake_artifact(ns, session, p1.id, content)
    a2 = make_intake_artifact(ns, session, p2.id, content)
    session.flush()
    assert a1.artifact_id != a2.artifact_id
    assert a1.project_id != a2.project_id
    assert a1.content_hash == a2.content_hash
    assert a1.version == 1 and a2.version == 1


def test_i4_cost_record_project_matches_invocation(ns, session):
    w = setup_executable_world(ns, session)
    inv = make_invocation(ns, w)
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    r = ex.execute(inv)
    assert r.error is None
    rows = session.execute(
        text("SELECT project_id, invocation_id FROM cost_records WHERE invocation_id = :i"),
        {"i": inv.invocation_id},
    ).all()
    assert rows
    for pid, iid in rows:
        assert pid == inv.project_id
        assert iid == inv.invocation_id


def test_i5_attempt_history_project_matches_invocation(ns, session):
    w = setup_executable_world(ns, session)
    inv = make_invocation(ns, w)
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    ex.execute(inv)
    rows = session.execute(
        text("SELECT project_id, invocation_id FROM attempt_history WHERE invocation_id = :i"),
        {"i": inv.invocation_id},
    ).all()
    assert rows
    for pid, iid in rows:
        assert pid == inv.project_id
        assert iid == inv.invocation_id


def test_i6_idempotency_key_hash_per_project(ns, session):
    from usf.services.idempotency import key_hash
    p1, p2 = uuid.uuid4(), uuid.uuid4()
    natural = "same-natural-key"
    h1 = key_hash(p1, "op", natural)
    h2 = key_hash(p2, "op", natural)
    assert h1 != h2


def test_i7_approve_does_not_change_project_id(ns, session):
    w = two_worlds(ns, session)
    before = ns.Artifacts().read(session, w.a1.artifact_id).project_id
    ns.Artifacts().approve(session, w.a1.artifact_id, "approver")
    session.flush()
    after = ns.Artifacts().read(session, w.a1.artifact_id).project_id
    assert before == after == w.p1.id


def test_i8_artifact_project_id_non_null(ns, session):
    two_worlds(ns, session)
    n_null = session.execute(
        text("SELECT count(*) FROM artifacts WHERE project_id IS NULL"),
    ).scalar_one()
    assert n_null == 0


def test_i9_cas_integrity_check(ns):
    from usf.storage.cas import LocalCasStore
    with tempfile.TemporaryDirectory() as td:
        cas = LocalCasStore(root=Path(td))
        h = cas.put(b"hello world")
        assert cas.get(h) == b"hello world"
        tampered = Path(td) / h[:2] / h
        tampered.write_bytes(b"tampered payload")
        with pytest.raises(ValueError):
            cas.get(h)


def test_i10_no_secrets_in_events(ns, session):
    w = setup_executable_world(ns, session)
    inv = make_invocation(ns, w)
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    ex.execute(inv)
    db_url = os.environ.get("DATABASE_URL", "")
    rows = session.execute(
        text("SELECT payload FROM events WHERE project_id = :p"),
        {"p": w.project.id},
    ).scalars().all()
    for payload in rows:
        s = str(payload)
        assert "DATABASE_URL" not in s
        if db_url and "://" in db_url:
            assert db_url not in s