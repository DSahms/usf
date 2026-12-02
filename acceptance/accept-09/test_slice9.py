"""Frozen acceptance tests for slice 9: agent registry, cell definitions, config versions."""
from __future__ import annotations

import json
import uuid
from decimal import Decimal
from types import SimpleNamespace

import pytest
from pydantic import ValidationError
from sqlalchemy import text


@pytest.fixture
def ns() -> SimpleNamespace:
    from usf.domain import errors
    from usf.services import agents, cells, seed

    return SimpleNamespace(errors=errors, agents=agents, cells=cells, seed=seed)


def _n(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def agent_cfg(ns, **over):
    base = dict(
        provider="fake", model="fake-1", system_prompt="You are an analyst.",
        tool_permissions=[], api_key_ref="FAKE_API_KEY",
        budget_tokens=10000, budget_cost_usd=Decimal("1.50"),
    )
    base.update(over)
    return ns.agents.AgentConfig(**base)


def cell_cfg(ns, primary, bench=None, **over):
    base = dict(
        purpose="Analyse a brief", input_contract="analyst.input",
        input_schema_version="1.0.0", output_contract="analyst.specification_draft",
        output_schema_version="1.0.0", primary_agent=primary,
        bench_agents=list(bench or []), tool_allowlist=[], timeout_s=60,
        max_attempts=3, concurrency=1, budget_tokens=50000,
        budget_cost_usd=Decimal("5.00"), budget_wall_clock_s=300,
        validation_policy="analyst.v1", escalation_policy="pause",
    )
    base.update(over)
    return ns.cells.CellConfig(**base)


def _mk_agent(ns, session, **over):
    name = _n("agent")
    ns.agents.create_agent(session, name, agent_cfg(ns, **over), "alice")
    return name


# ---- agents -------------------------------------------------------------

def test_create_agent_returns_v1(ns, session):
    name, cfg = _n("agent"), agent_cfg(ns)
    v = ns.agents.create_agent(session, name, cfg, "alice")
    assert v.name == name and v.version == 1
    assert v.config == cfg and v.created_by == "alice"


def test_edit_agent_makes_v2_and_preserves_v1(ns, session):
    name, c1, c2 = _n("agent"), agent_cfg(ns), agent_cfg(ns, model="fake-2")
    ns.agents.create_agent(session, name, c1, "alice")
    v2 = ns.agents.edit_agent(session, name, c2, "bob")
    assert v2.version == 2 and v2.config == c2 and v2.created_by == "bob"
    v1 = ns.agents.get_agent(session, name, 1)
    assert v1.version == 1 and v1.config == c1 and v1.created_by == "alice"


def test_get_agent_latest_and_pinned(ns, session):
    name = _mk_agent(ns, session)
    ns.agents.edit_agent(session, name, agent_cfg(ns, model="fake-2"), "bob")
    assert ns.agents.get_agent(session, name).version == 2
    assert ns.agents.get_agent(session, name, 1).config.model == "fake-1"


def test_list_agent_versions_ascending(ns, session):
    name = _mk_agent(ns, session)
    ns.agents.edit_agent(session, name, agent_cfg(ns, model="fake-2"), "bob")
    ns.agents.edit_agent(session, name, agent_cfg(ns, model="fake-3"), "bob")
    assert [v.version for v in ns.agents.list_agent_versions(session, name)] == [1, 2, 3]


def test_duplicate_agent_name_rejected(ns, session):
    name = _mk_agent(ns, session)
    with pytest.raises(ns.errors.DuplicateName) as e:
        ns.agents.create_agent(session, name, agent_cfg(ns), "alice")
    assert e.value.code == "duplicate_name"
    assert len(ns.agents.list_agent_versions(session, name)) == 1


def test_missing_agent_raises_config_not_found(ns, session):
    missing = _n("agent")
    with pytest.raises(ns.errors.ConfigNotFound) as e:
        ns.agents.get_agent(session, missing)
    assert e.value.code == "config_not_found"
    with pytest.raises(ns.errors.ConfigNotFound):
        ns.agents.edit_agent(session, missing, agent_cfg(ns), "alice")
    real = _mk_agent(ns, session)
    with pytest.raises(ns.errors.ConfigNotFound):
        ns.agents.get_agent(session, real, 99)


@pytest.mark.parametrize(
    "over",
    [{"api_key": "sk-live-abc123"}, {"api_key_ref": "sk-live-abc123"}, {"api_key_ref": ""}],
)
def test_agent_config_rejects_secret_values(ns, over):
    with pytest.raises(ValidationError):
        agent_cfg(ns, **over)


def test_agent_row_stores_ref_only(ns, session):
    name = _mk_agent(ns, session)
    raw = session.execute(
        text(
            "SELECT av.config FROM agent_versions av "
            "JOIN agents a ON a.agent_id = av.agent_id WHERE a.name = :n"
        ),
        {"n": name},
    ).scalar_one()
    assert raw["api_key_ref"] == "FAKE_API_KEY"
    assert set(raw.keys()) == set(ns.agents.AgentConfig.model_fields)


# ---- cells --------------------------------------------------------------

def test_create_and_edit_cell(ns, session):
    a, c = _mk_agent(ns, session), _n("cell")
    c1, c2 = cell_cfg(ns, a), cell_cfg(ns, a, max_attempts=5)
    v1 = ns.cells.create_cell(session, c, c1, "alice")
    assert v1.version == 1 and v1.config == c1 and v1.name == c
    v2 = ns.cells.edit_cell(session, c, c2, "bob")
    assert v2.version == 2 and v2.config == c2
    assert ns.cells.get_cell(session, c, 1).config == c1
    assert ns.cells.get_cell(session, c).version == 2
    assert [v.version for v in ns.cells.list_cell_versions(session, c)] == [1, 2]


def test_cell_concurrency_above_one_rejected(ns, session):
    a, c = _mk_agent(ns, session), _n("cell")
    with pytest.raises(ns.errors.ConcurrencyUnsupported) as e:
        ns.cells.create_cell(session, c, cell_cfg(ns, a, concurrency=2), "alice")
    assert e.value.code == "concurrency_unsupported"
    n = session.execute(text("SELECT count(*) FROM cells WHERE name = :n"), {"n": c}).scalar_one()
    assert n == 0
    ns.cells.create_cell(session, c, cell_cfg(ns, a), "alice")
    with pytest.raises(ns.errors.ConcurrencyUnsupported):
        ns.cells.edit_cell(session, c, cell_cfg(ns, a, concurrency=3), "alice")
    assert len(ns.cells.list_cell_versions(session, c)) == 1


def test_cell_unknown_agent_rejected(ns, session):
    a, c = _mk_agent(ns, session), _n("cell")
    with pytest.raises(ns.errors.ConfigNotFound) as e:
        ns.cells.create_cell(session, c, cell_cfg(ns, _n("ghost")), "alice")
    assert e.value.code == "config_not_found"
    with pytest.raises(ns.errors.ConfigNotFound):
        ns.cells.create_cell(session, c, cell_cfg(ns, a, bench=[_n("ghost")]), "alice")
    n = session.execute(text("SELECT count(*) FROM cells WHERE name = :n"), {"n": c}).scalar_one()
    assert n == 0


@pytest.mark.parametrize(
    "over",
    [{"timeout_s": 0}, {"max_attempts": 0}, {"concurrency": 0}, {"escalation_policy": "ignore"}],
)
def test_cell_config_bounds(ns, over):
    with pytest.raises(ValidationError):
        cell_cfg(ns, "any-agent", **over)


def test_cell_primary_not_in_bench(ns):
    with pytest.raises(ValidationError):
        cell_cfg(ns, "same-agent", bench=["same-agent"])


# ---- cross-cutting ------------------------------------------------------

def test_reconstructability_round_trip(ns, session):
    name = _n("agent")
    cfgs = [agent_cfg(ns, model=f"fake-{i}", budget_tokens=1000 * i) for i in (1, 2, 3)]
    ns.agents.create_agent(session, name, cfgs[0], "alice")
    ns.agents.edit_agent(session, name, cfgs[1], "alice")
    ns.agents.edit_agent(session, name, cfgs[2], "alice")
    for i, cfg in enumerate(cfgs, start=1):
        assert ns.agents.get_agent(session, name, i).config == cfg


def test_services_do_not_commit(ns, session):
    name = _n("agent")
    ns.agents.create_agent(session, name, agent_cfg(ns), "alice")
    session.rollback()
    with pytest.raises(ns.errors.ConfigNotFound):
        ns.agents.get_agent(session, name)


def test_agent_and_cell_namespaces_are_separate(ns, session):
    shared = _n("shared")
    ns.agents.create_agent(session, shared, agent_cfg(ns), "alice")
    ns.cells.create_cell(session, shared, cell_cfg(ns, shared), "alice")
    assert ns.agents.get_agent(session, shared).version == 1
    assert ns.cells.get_cell(session, shared).version == 1


# ---- seeding ------------------------------------------------------------

def _doc(an, cn, acfg, ccfg):
    return {
        "agents": [{"name": an, "config": acfg.model_dump(mode="json")}],
        "cells": [{"name": cn, "config": ccfg.model_dump(mode="json")}],
    }


def test_seed_creates_then_is_idempotent(ns, session):
    an, cn = _n("agent"), _n("cell")
    doc = _doc(an, cn, agent_cfg(ns), cell_cfg(ns, an))
    assert ns.seed.seed_registry(session, doc, "seeder") == [f"agent:{an}@v1", f"cell:{cn}@v1"]
    assert ns.seed.seed_registry(session, doc, "seeder") == []
    assert len(ns.agents.list_agent_versions(session, an)) == 1
    assert len(ns.cells.list_cell_versions(session, cn)) == 1


def test_seed_changed_config_makes_new_version(ns, session):
    an, cn = _n("agent"), _n("cell")
    ccfg = cell_cfg(ns, an)
    ns.seed.seed_registry(session, _doc(an, cn, agent_cfg(ns), ccfg), "seeder")
    changed = _doc(an, cn, agent_cfg(ns, model="fake-2"), ccfg)
    assert ns.seed.seed_registry(session, changed, "seeder") == [f"agent:{an}@v2"]
    assert ns.agents.get_agent(session, an).config.model == "fake-2"


def test_load_seed_file_reads_json(ns, tmp_path):
    doc = _doc("a1", "c1", agent_cfg(ns), cell_cfg(ns, "a1"))
    p = tmp_path / "seed.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    assert ns.seed.load_seed_file(p) == doc