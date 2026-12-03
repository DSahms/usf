"""Frozen acceptance tests for slice 11a: cell executor happy path (Ruling 20)."""
from __future__ import annotations

import dataclasses

import pytest
from sqlalchemy import text

from helpers11 import EchoGateway, make_invocation, price_table


def test_invocation_and_result_are_dataclasses_with_frozen_fields(ns):
    assert dataclasses.is_dataclass(ns.Invocation)
    assert dataclasses.is_dataclass(ns.ExecutionResult)
    assert {f.name for f in dataclasses.fields(ns.Invocation)} == {
        "invocation_id", "project_id", "cell_id", "cell_version", "input_artifact_id",
    }
    assert {f.name for f in dataclasses.fields(ns.ExecutionResult)} == {
        "invocation_id", "artifact_id", "error",
    }


def test_executor_implements_execute(ns):
    assert hasattr(ns.ex.PgExecutor, "execute")


def test_happy_path_returns_artifact(ns, session, world):
    inv = make_invocation(ns, world)
    gw = EchoGateway()
    ex = ns.ex.PgExecutor(session=session, gateway=gw, prices=price_table(ns))
    result = ex.execute(inv)
    assert isinstance(result, ns.ExecutionResult)
    assert result.invocation_id == inv.invocation_id
    assert result.error is None
    assert result.artifact_id is not None
    assert gw.calls == 1


def test_artifact_fields_and_lineage(ns, session, world):
    inv = make_invocation(ns, world)
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    result = ex.execute(inv)
    row = ns.artifact_repo.get(session, result.artifact_id)
    assert row is not None
    assert row.project_id == world.project.id
    assert row.type == "test.output"
    assert row.schema_version == "1.0.0"
    assert row.version == 1
    assert row.creator == f"agent:{world.agent}"
    assert ns.artifact_repo.get_parents(session, result.artifact_id) == [
        world.input.artifact_id
    ]


def test_artifact_content_is_gateway_text(ns, session, world):
    inv = make_invocation(ns, world)
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    result = ex.execute(inv)
    read = ns.Artifacts().read(session, result.artifact_id)
    assert read.content == world.input_bytes


def test_admitted_event_recorded(ns, session, world):
    inv = make_invocation(ns, world)
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    ex.execute(inv)
    types = session.execute(
        text("SELECT event_type FROM events WHERE project_id = :p"),
        {"p": world.project.id},
    ).scalars().all()
    assert "artifact.admitted" in types


def test_cost_recorded_once(ns, session, world):
    inv = make_invocation(ns, world)
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    ex.execute(inv)
    recs = ns.cost.list_cost_records(session, inv.invocation_id)
    assert len(recs) == 1
    assert recs[0].cell_name == world.cell
    assert recs[0].agent_name == world.agent


def test_attempt_history_records_success(ns, session, world):
    inv = make_invocation(ns, world)
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    ex.execute(inv)
    rows = session.execute(
        text(
            "SELECT attempt_number, outcome FROM attempt_history "
            "WHERE invocation_id = :i ORDER BY attempt_number"
        ),
        {"i": inv.invocation_id},
    ).all()
    assert rows == [(1, "success")]


def test_executor_does_not_commit(ns, session, world):
    """Caller owns the transaction: a rollback after execute undoes everything."""
    inv = make_invocation(ns, world)
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    result = ex.execute(inv)
    aid = result.artifact_id
    session.rollback()
    assert ns.artifact_repo.get(session, aid) is None
    n = session.execute(
        text("SELECT count(*) FROM attempt_history WHERE invocation_id = :i"),
        {"i": inv.invocation_id},
    ).scalar_one()
    assert n == 0


def test_missing_cell_raises_config_not_found(ns, session, world):
    from helpers11 import new_name
    inv = make_invocation(ns, world, cell_id=new_name("ghost"))
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    with pytest.raises(ns.errors.ConfigNotFound):
        ex.execute(inv)


def test_missing_input_artifact_raises_value_error(ns, session, world):
    import uuid
    inv = make_invocation(ns, world, input_artifact_id=uuid.uuid4())
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    with pytest.raises(ValueError):
        ex.execute(inv)