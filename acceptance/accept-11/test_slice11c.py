"""Frozen acceptance tests for slice 11c: budget stop inside executor (Ruling 20)."""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import text

from helpers11 import WrongGateway, make_invocation, price_table


def _breach_agent(session, name, tokens):
    session.execute(
        text(
            "UPDATE agent_versions av SET config = jsonb_set(config, '{budget_tokens}', :t) "
            "FROM agents a WHERE av.agent_id = a.agent_id AND a.name = :n"
        ),
        {"t": str(tokens), "n": name},
    )
    session.flush()


def _attempts(session, inv):
    return session.execute(
        text("SELECT outcome FROM attempt_history WHERE invocation_id = :i ORDER BY attempt_number"),
        {"i": inv.invocation_id},
    ).scalars().all()


def test_budget_breach_stops_and_records(ns, session, world):
    # 40-token agent budget; WrongGateway costs 10 prompt + 5 completion per call.
    # Attempt 1: 15 tokens, validation fails (retry). Attempt 2: pre-check 15<40 pass;
    # call adds 15 => 30 total, still under; attempt 3 pushes past. But max_attempts=3,
    # so the third attempt breaches the budget BEFORE the retry-exhaustion path.
    _breach_agent(session, world.agent, tokens=20)
    inv = make_invocation(ns, world)
    gw = WrongGateway()
    ex = ns.ex.PgExecutor(session=session, gateway=gw, prices=price_table(ns))
    result = ex.execute(inv)
    assert result.error == "budget_exceeded"
    assert result.artifact_id is None
    outcomes = list(_attempts(session, inv))
    assert "budget_exceeded" in outcomes


def test_budget_breach_emits_event(ns, session, world):
    _breach_agent(session, world.agent, tokens=20)
    inv = make_invocation(ns, world)
    ex = ns.ex.PgExecutor(session=session, gateway=WrongGateway(), prices=price_table(ns))
    ex.execute(inv)
    types = session.execute(
        text("SELECT event_type FROM events WHERE project_id = :p"),
        {"p": world.project.id},
    ).scalars().all()
    assert "budget.breached" in types


def test_budget_breach_produces_no_artifact(ns, session, world):
    _breach_agent(session, world.agent, tokens=20)
    inv = make_invocation(ns, world)
    ex = ns.ex.PgExecutor(session=session, gateway=WrongGateway(), prices=price_table(ns))
    result = ex.execute(inv)
    rows = session.execute(
        text("SELECT count(*) FROM artifacts WHERE project_id = :p AND type = 'test.output'"),
        {"p": world.project.id},
    ).scalar_one()
    assert rows == 0
    assert result.artifact_id is None


def test_failed_event_after_retry_exhaustion(ns, session, world):
    # Budget is generous; retries exhaust normally.
    inv = make_invocation(ns, world)
    ex = ns.ex.PgExecutor(session=session, gateway=WrongGateway(), prices=price_table(ns))
    ex.execute(inv)
    types = session.execute(
        text("SELECT event_type FROM events WHERE project_id = :p"),
        {"p": world.project.id},
    ).scalars().all()
    assert "invocation.failed" in types