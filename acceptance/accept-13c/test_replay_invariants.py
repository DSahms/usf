"""Frozen replay invariants R1-R8 (Ruling 28)."""
from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import text

from helpers13c import (
    ScriptedGateway, json_response, make_invocation, price_table, valid_output,
)


def _run_once(ns, session, world):
    out = valid_output(world.project.id, world.input.artifact_id)
    gw = ScriptedGateway([json_response(out)])
    ex = ns.ex.PgExecutor(session=session, gateway=gw, prices=price_table(ns))
    inv = make_invocation(ns, world)
    return inv, ex.execute(inv)


def test_r1_events_are_append_only(ns, session, analyst_world):
    before = {r[0] for r in session.execute(
        text("SELECT event_id FROM events WHERE project_id = :p"),
        {"p": analyst_world.project.id},
    ).all()}
    _run_once(ns, session, analyst_world)
    after = {r[0] for r in session.execute(
        text("SELECT event_id FROM events WHERE project_id = :p"),
        {"p": analyst_world.project.id},
    ).all()}
    assert before <= after


def test_r2_phase_reconstructable_from_events(ns, session):
    proj = ns.projects.create(session, name="r2", phase="intake")
    snap = ns.wf.PgWorkflowEngine().start(session, proj.id)
    session.commit()
    ns.wf.PgWorkflowEngine().signal(
        snap.execution_id, "intake_to_analysis",
        {"actor_role": "system", "actor_id": "system",
         "guard_results": {"intake_artifact_admitted": True}},
    )
    last = session.execute(
        text(
            "SELECT payload FROM events WHERE workflow_execution_id = :e "
            "AND event_type = 'workflow.transitioned' "
            "ORDER BY created_at DESC LIMIT 1"
        ),
        {"e": snap.execution_id},
    ).scalar_one()
    current = session.execute(
        text("SELECT current_phase FROM workflow_executions WHERE execution_id = :e"),
        {"e": snap.execution_id},
    ).scalar_one()
    assert current == last["to_phase"]


def test_r3_artifact_versions_contiguous(ns, session, analyst_world):
    _run_once(ns, session, analyst_world)
    _run_once(ns, session, analyst_world)
    _run_once(ns, session, analyst_world)
    versions = session.execute(
        text(
            "SELECT version FROM artifacts WHERE project_id = :p "
            "AND type = 'analyst.specification_draft' ORDER BY version"
        ),
        {"p": analyst_world.project.id},
    ).scalars().all()
    assert versions == [1, 2, 3]


def test_r4_cost_sum_matches_meter(ns, session, analyst_world):
    inv, _ = _run_once(ns, session, analyst_world)
    total = session.execute(
        text("SELECT COALESCE(SUM(cost_usd), 0) FROM cost_records WHERE invocation_id = :i"),
        {"i": inv.invocation_id},
    ).scalar_one()
    assert Decimal(str(total)) == Decimal("0.01")


def test_r5_attempt_history_monotonic(ns, session, analyst_world):
    inv, result = _run_once(ns, session, analyst_world)
    nums = session.execute(
        text(
            "SELECT attempt_number FROM attempt_history WHERE invocation_id = :i "
            "ORDER BY attempt_number"
        ),
        {"i": inv.invocation_id},
    ).scalars().all()
    assert nums == list(range(1, len(nums) + 1))
    assert result.error is None


def test_r6_signal_replay_no_new_events(ns, session):
    proj = ns.projects.create(session, name="r6", phase="intake")
    snap = ns.wf.PgWorkflowEngine().start(session, proj.id)
    session.commit()
    payload = {"actor_role": "system", "actor_id": "system",
               "guard_results": {"intake_artifact_admitted": True}}
    ns.wf.PgWorkflowEngine().signal(snap.execution_id, "intake_to_analysis", payload)
    n_before = session.execute(
        text("SELECT count(*) FROM events WHERE project_id = :p"), {"p": proj.id},
    ).scalar_one()
    ns.wf.PgWorkflowEngine().signal(snap.execution_id, "intake_to_analysis", payload)
    n_after = session.execute(
        text("SELECT count(*) FROM events WHERE project_id = :p"), {"p": proj.id},
    ).scalar_one()
    assert n_after == n_before


def test_r7_cross_project_denial(ns, session, analyst_world):
    from usf.services.artifacts import CrossProjectViolation
    other = ns.projects.create(session, name="other", phase="intake")
    with pytest.raises(CrossProjectViolation):
        ns.Artifacts().read_scoped(session, analyst_world.input.artifact_id, other.id)


def test_r8_content_hash_deterministic(ns, session, analyst_world):
    _, r1 = _run_once(ns, session, analyst_world)
    _, r2 = _run_once(ns, session, analyst_world)
    h1 = session.execute(
        text("SELECT content_hash FROM artifacts WHERE artifact_id = :a"),
        {"a": r1.artifact_id},
    ).scalar_one()
    h2 = session.execute(
        text("SELECT content_hash FROM artifacts WHERE artifact_id = :a"),
        {"a": r2.artifact_id},
    ).scalar_one()
    assert h1 == h2