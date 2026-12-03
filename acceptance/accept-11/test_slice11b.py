"""Frozen acceptance tests for slice 11b: retries and timeouts (Ruling 20)."""
from __future__ import annotations

import pytest
from sqlalchemy import text

from helpers11 import (
    EchoGateway, SlowGateway, SequencedGateway, WrongGateway,
    cell_cfg, make_invocation, price_table,
)


def _attempts(session, inv):
    return session.execute(
        text(
            "SELECT attempt_number, outcome FROM attempt_history "
            "WHERE invocation_id = :i ORDER BY attempt_number"
        ),
        {"i": inv.invocation_id},
    ).all()


def test_retry_succeeds_after_two_failures(ns, session, world):
    inv = make_invocation(ns, world)
    good = EchoGateway().complete(  # fabricate a good response
        type("R", (), {"user_prompt": world.input_bytes.decode(), "model": "fake-1"})()
    )
    gw = SequencedGateway([
        ns.errors.GatewayError("transient-1"),
        ns.errors.GatewayError("transient-2"),
        good,
    ])
    ex = ns.ex.PgExecutor(session=session, gateway=gw, prices=price_table(ns))
    result = ex.execute(inv)
    assert result.error is None and result.artifact_id is not None
    assert gw.calls == 3
    assert _attempts(session, inv) == [
        (1, "gateway_error"), (2, "gateway_error"), (3, "success"),
    ]


def test_retry_exhausted_returns_error_no_artifact(ns, session, world):
    inv = make_invocation(ns, world)
    gw = SequencedGateway([
        ns.errors.GatewayError("a"), ns.errors.GatewayError("b"), ns.errors.GatewayError("c"),
    ])
    ex = ns.ex.PgExecutor(session=session, gateway=gw, prices=price_table(ns))
    result = ex.execute(inv)
    assert result.error is not None
    assert result.artifact_id is None
    assert gw.calls == 3
    outcomes = [r[1] for r in _attempts(session, inv)]
    assert outcomes == ["gateway_error"] * 3


def test_validation_failure_triggers_retry(ns, session, world):
    inv = make_invocation(ns, world)
    gw = SequencedGateway([WrongGateway().complete.__get__(WrongGateway()), EchoGateway().complete.__get__(EchoGateway())])
    # simpler: use a dedicated sequence of responses
    from usf.gateway.protocol import GatewayResponse
    wrong = GatewayResponse(text="WRONG", model="fake-1", prompt_tokens=10,
                            completion_tokens=5, cost_usd=__import__("decimal").Decimal("0.01"))
    right = GatewayResponse(text=world.input_bytes.decode(), model="fake-1",
                            prompt_tokens=10, completion_tokens=10,
                            cost_usd=__import__("decimal").Decimal("0.01"))
    gw = SequencedGateway([wrong, right])
    ex = ns.ex.PgExecutor(session=session, gateway=gw, prices=price_table(ns))
    result = ex.execute(inv)
    assert result.error is None and result.artifact_id is not None
    assert [r[1] for r in _attempts(session, inv)] == ["validation_error", "success"]


def test_validation_exhausted_returns_error(ns, session, world):
    inv = make_invocation(ns, world)
    gw = WrongGateway()
    ex = ns.ex.PgExecutor(session=session, gateway=gw, prices=price_table(ns))
    result = ex.execute(inv)
    assert result.error is not None
    assert result.artifact_id is None
    assert gw.calls == 3
    assert [r[1] for r in _attempts(session, inv)] == ["validation_error"] * 3


def test_timeout_marks_attempt_and_escalates(ns, session, world):
    from helpers11 import cell_cfg as _cc
    ns.cells.edit_cell(session, world.cell,
                       _cc(ns, world.agent, timeout_s=1, max_attempts=1), "approver")
    session.flush()
    inv = make_invocation(ns, world, cell_version=2)
    good = EchoGateway().complete(
        type("R", (), {"user_prompt": world.input_bytes.decode(), "model": "fake-1"})()
    )
    gw = SlowGateway(seconds=1.5, response=good)
    ex = ns.ex.PgExecutor(session=session, gateway=gw, prices=price_table(ns))
    result = ex.execute(inv)
    assert result.error is not None
    assert result.artifact_id is None
    assert gw.calls == 1
    assert _attempts(session, inv) == [(1, "timeout")]


def test_max_attempts_controls_retry_count(ns, session, world):
    from helpers11 import cell_cfg as _cc
    ns.cells.edit_cell(session, world.cell,
                       _cc(ns, world.agent, max_attempts=1), "approver")
    session.flush()
    inv = make_invocation(ns, world, cell_version=2)
    gw = WrongGateway()
    ex = ns.ex.PgExecutor(session=session, gateway=gw, prices=price_table(ns))
    result = ex.execute(inv)
    assert result.error is not None and gw.calls == 1
    assert len(_attempts(session, inv)) == 1