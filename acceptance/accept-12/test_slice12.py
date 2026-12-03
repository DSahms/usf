"""Frozen acceptance tests for slice 12: bench substitution (Ruling 22)."""
from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import text

from helpers12 import (
    EchoGateway, SequencedGateway, WrongGateway,
    agent_cfg, cell_cfg, make_invocation, new_name, price_table,
)


def _add_bench(world, ns, session, count=1):
    names = []
    for _ in range(count):
        n = new_name("bench")
        ns.agents.create_agent(session, n, agent_cfg(ns), "approver")
        names.append(n)
    cfg = ns.cells.get_cell(session, world.cell).config
    new_cfg = cfg.model_copy(update={"bench_agents": list(cfg.bench_agents) + names})
    ns.cells.edit_cell(session, world.cell, new_cfg, "approver")
    session.flush()
    return names


def _events(session, project_id):
    return session.execute(
        text("SELECT event_type, payload FROM events WHERE project_id = :p ORDER BY created_at"),
        {"p": project_id},
    ).all()


def _artifacts_of_type(session, project_id, type_):
    return session.execute(
        text("SELECT artifact_id, version, approval_status FROM artifacts "
             "WHERE project_id = :p AND type = :t ORDER BY version"),
        {"p": project_id, "t": type_},
    ).all()


def _good(world):
    from usf.gateway.protocol import GatewayResponse
    return GatewayResponse(
        text=world.input_bytes.decode(), model="fake-1",
        prompt_tokens=10, completion_tokens=10,
        cost_usd=Decimal("0.01"),
    )


def _errs(n):
    from usf.domain.errors import GatewayError
    return [GatewayError(f"e{i}") for i in range(n)]


# ---- interface surface ----

def test_executor_has_execute_with_agent(ns):
    assert hasattr(ns.ex.PgExecutor, "execute_with_agent")


def test_execute_still_uses_primary_agent(ns, session, world):
    inv = make_invocation(ns, world)
    gw = EchoGateway()
    ex = ns.ex.PgExecutor(session=session, gateway=gw, prices=price_table(ns))
    result = ex.execute(inv)
    assert result.error is None and result.artifact_id is not None
    recs = ns.cost.list_cost_records(session, inv.invocation_id)
    assert any(r.agent_name == world.agent for r in recs)


def test_execute_with_agent_uses_named_agent(ns, session, world):
    bench = _add_bench(world, ns, session, 1)[0]
    inv = make_invocation(ns, world, cell_version=2)
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    result = ex.execute_with_agent(inv, bench)
    assert result.error is None and result.artifact_id is not None
    recs = ns.cost.list_cost_records(session, inv.invocation_id)
    assert any(r.agent_name == bench for r in recs)


# ---- auto substitution ----

def test_auto_no_substitution_when_primary_succeeds(ns, session, world):
    _add_bench(world, ns, session, 1)
    inv = make_invocation(ns, world, cell_version=2)
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    sub = ns.subst.SubstitutionService(executor=ex, session=session)
    result = sub.auto(inv)
    assert result.error is None
    types = [e[0] for e in _events(session, world.project.id)]
    assert "bench.substituted" not in types


def test_auto_falls_through_to_first_bench(ns, session, world):
    bench = _add_bench(world, ns, session, 1)[0]
    inv = make_invocation(ns, world, cell_version=2)
    gw = SequencedGateway(_errs(3) + [_good(world)])
    ex = ns.ex.PgExecutor(session=session, gateway=gw, prices=price_table(ns))
    sub = ns.subst.SubstitutionService(executor=ex, session=session)
    result = sub.auto(inv)
    assert result.error is None and result.artifact_id is not None
    assert gw.calls == 4
    sub_evts = [e for e in _events(session, world.project.id) if e[0] == "bench.substituted"]
    assert len(sub_evts) == 1
    p = sub_evts[0][1]
    assert p["from_agent"] == world.agent
    assert p["to_agent"] == bench
    assert p["reason"] == "auto_failure"


def test_auto_tries_bench_in_order(ns, session, world):
    b1, b2 = _add_bench(world, ns, session, 2)
    inv = make_invocation(ns, world, cell_version=2)
    gw = SequencedGateway(_errs(6) + [_good(world)])
    ex = ns.ex.PgExecutor(session=session, gateway=gw, prices=price_table(ns))
    sub = ns.subst.SubstitutionService(executor=ex, session=session)
    result = sub.auto(inv)
    assert result.error is None and result.artifact_id is not None
    assert gw.calls == 7
    sub_evts = [e for e in _events(session, world.project.id) if e[0] == "bench.substituted"]
    assert [e[1]["to_agent"] for e in sub_evts] == [b1, b2]


def test_auto_exhausted_all_agents_returns_error(ns, session, world):
    _add_bench(world, ns, session, 1)
    inv = make_invocation(ns, world, cell_version=2)
    ex = ns.ex.PgExecutor(session=session, gateway=WrongGateway(), prices=price_table(ns))
    sub = ns.subst.SubstitutionService(executor=ex, session=session)
    result = sub.auto(inv)
    assert result.error is not None
    assert result.artifact_id is None


# ---- admin-directed ----

def test_admin_uses_named_bench_agent(ns, session, world):
    bench = _add_bench(world, ns, session, 1)[0]
    inv = make_invocation(ns, world, cell_version=2)
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    sub = ns.subst.SubstitutionService(executor=ex, session=session)
    result = sub.admin(inv, agent_name=bench, actor="approver")
    assert result.error is None and result.artifact_id is not None
    sub_evts = [e for e in _events(session, world.project.id) if e[0] == "bench.substituted"]
    assert len(sub_evts) == 1
    assert sub_evts[0][1]["reason"] == "admin_directed"
    assert sub_evts[0][1]["to_agent"] == bench
    assert sub_evts[0][1]["actor"] == "approver"


def test_admin_rejects_agent_not_on_bench(ns, session, world):
    _add_bench(world, ns, session, 1)
    off = new_name("off")
    ns.agents.create_agent(session, off, agent_cfg(ns), "approver")
    session.flush()
    inv = make_invocation(ns, world, cell_version=2)
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    sub = ns.subst.SubstitutionService(executor=ex, session=session)
    with pytest.raises(ns.subst.NotOnBench) as e:
        sub.admin(inv, agent_name=off, actor="approver")
    assert e.value.code == "not_on_bench"


# ---- off-bench ----

def test_off_bench_creates_variant_artifact(ns, session, world):
    off = new_name("off")
    ns.agents.create_agent(session, off, agent_cfg(ns), "approver")
    session.flush()
    inv = make_invocation(ns, world)
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    sub = ns.subst.SubstitutionService(executor=ex, session=session)
    result = sub.off_bench(inv, agent_name=off, actor="approver")
    assert result.error is None and result.artifact_id is not None
    rows = _artifacts_of_type(session, world.project.id, "test.output.variant")
    assert len(rows) == 1
    types = [e[0] for e in _events(session, world.project.id)]
    assert "bench.off_bench_variant" in types
    assert "artifact.admitted" not in types


def test_off_bench_does_not_replace_approved(ns, session, world):
    inv1 = make_invocation(ns, world)
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    r1 = ex.execute(inv1)
    assert r1.artifact_id is not None
    ns.Artifacts().approve(session, r1.artifact_id, "approver")
    session.flush()
    before = _artifacts_of_type(session, world.project.id, "test.output")
    assert len(before) == 1 and before[0][2] == "approved"
    off = new_name("off")
    ns.agents.create_agent(session, off, agent_cfg(ns), "approver")
    session.flush()
    inv2 = make_invocation(ns, world)
    sub = ns.subst.SubstitutionService(executor=ex, session=session)
    r2 = sub.off_bench(inv2, agent_name=off, actor="approver")
    assert r2.error is None and r2.artifact_id is not None
    after = _artifacts_of_type(session, world.project.id, "test.output")
    assert after == before


def test_off_bench_rejects_agent_on_bench(ns, session, world):
    bench = _add_bench(world, ns, session, 1)[0]
    inv = make_invocation(ns, world, cell_version=2)
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    sub = ns.subst.SubstitutionService(executor=ex, session=session)
    with pytest.raises(ns.subst.AlreadyOnBench) as e:
        sub.off_bench(inv, agent_name=bench, actor="approver")
    assert e.value.code == "already_on_bench"


# ---- cross-cutting ----

def test_substitution_does_not_commit(ns, session, world):
    bench = _add_bench(world, ns, session, 1)[0]
    inv = make_invocation(ns, world, cell_version=2)
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    sub = ns.subst.SubstitutionService(executor=ex, session=session)
    sub.admin(inv, agent_name=bench, actor="approver")
    session.rollback()
    n = session.execute(
        text("SELECT count(*) FROM artifacts WHERE project_id = :p AND type = 'test.output'"),
        {"p": world.project.id},
    ).scalar_one()
    assert n == 0