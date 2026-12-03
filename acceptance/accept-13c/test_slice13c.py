"""Frozen acceptance tests for slice 13c: analyst cell + analyst.v1 policy."""
from __future__ import annotations

import uuid
from decimal import Decimal

import pytest

from helpers13c import (
    ScriptedGateway, brief_bytes, json_response, load_seed,
    make_invocation, price_table, valid_output,
)


def test_seed_doc_shapes_valid(ns, session):
    doc = load_seed()
    assert "agents" in doc and "cells" in doc
    a = doc["agents"][0]
    c = doc["cells"][0]
    assert a["name"] == "analyst-primary"
    assert c["name"] == "analyst-cell"
    assert c["config"]["validation_policy"] == "analyst.v1"
    assert c["config"]["input_contract"] == "analyst.input"
    assert c["config"]["output_contract"] == "analyst.specification_draft"


def test_seed_creates_analyst_agent_and_cell(ns, session):
    out = ns.seed.seed_registry(session, load_seed(), "approver")
    assert "agent:analyst-primary@v1" in out
    assert "cell:analyst-cell@v1" in out
    assert ns.cells.get_cell(session, "analyst-cell").config.validation_policy == "analyst.v1"


def test_seed_is_idempotent(ns, session):
    doc = load_seed()
    ns.seed.seed_registry(session, doc, "approver")
    assert ns.seed.seed_registry(session, doc, "approver") == []


def test_policy_accepts_valid_output(ns, session, analyst_world):
    out = valid_output(analyst_world.project.id, analyst_world.input.artifact_id)
    gw = ScriptedGateway([json_response(out)])
    ex = ns.ex.PgExecutor(session=session, gateway=gw, prices=price_table(ns))
    result = ex.execute(make_invocation(ns, analyst_world))
    assert result.error is None and result.artifact_id is not None
    row = ns.artifact_repo.get(session, result.artifact_id)
    assert row.type == "analyst.specification_draft"
    assert row.schema_version == "1.0.0"


def test_policy_rejects_a001_project_mismatch(ns, session, analyst_world):
    bad = valid_output(uuid.uuid4(), analyst_world.input.artifact_id)
    gw = ScriptedGateway([json_response(bad), json_response(bad)])
    ex = ns.ex.PgExecutor(session=session, gateway=gw, prices=price_table(ns))
    result = ex.execute(make_invocation(ns, analyst_world))
    assert result.error == "validation_error"
    assert result.artifact_id is None


def test_policy_rejects_a002_duplicate_id(ns, session, analyst_world):
    out = valid_output(analyst_world.project.id, analyst_world.input.artifact_id)
    dup = dict(out["requirements"][0])
    out["requirements"].append(dup)
    gw = ScriptedGateway([json_response(out), json_response(out)])
    ex = ns.ex.PgExecutor(session=session, gateway=gw, prices=price_table(ns))
    result = ex.execute(make_invocation(ns, analyst_world))
    assert result.error == "validation_error"


def test_policy_rejects_a003_unknown_source_ref(ns, session, analyst_world):
    bad = valid_output(analyst_world.project.id, uuid.uuid4())
    gw = ScriptedGateway([json_response(bad), json_response(bad)])
    ex = ns.ex.PgExecutor(session=session, gateway=gw, prices=price_table(ns))
    result = ex.execute(make_invocation(ns, analyst_world))
    assert result.error == "validation_error"


def test_policy_rejects_a004_duplicate_text(ns, session, analyst_world):
    out = valid_output(analyst_world.project.id, analyst_world.input.artifact_id)
    second = dict(out["requirements"][0])
    second["id"] = "REQ-002"
    second["text"] = second["text"].upper()
    out["requirements"].append(second)
    gw = ScriptedGateway([json_response(out), json_response(out)])
    ex = ns.ex.PgExecutor(session=session, gateway=gw, prices=price_table(ns))
    result = ex.execute(make_invocation(ns, analyst_world))
    assert result.error == "validation_error"


def test_policy_rejects_non_json(ns, session, analyst_world):
    bad = ns.proto.GatewayResponse(
        text="not json at all", model="fake-1",
        prompt_tokens=10, completion_tokens=5, cost_usd=Decimal("0.01"),
    )
    gw = ScriptedGateway([bad, bad])
    ex = ns.ex.PgExecutor(session=session, gateway=gw, prices=price_table(ns))
    result = ex.execute(make_invocation(ns, analyst_world))
    assert result.error == "validation_error"


def test_policy_rejects_missing_required_field(ns, session, analyst_world):
    out = valid_output(analyst_world.project.id, analyst_world.input.artifact_id)
    del out["requirements"]
    gw = ScriptedGateway([json_response(out), json_response(out)])
    ex = ns.ex.PgExecutor(session=session, gateway=gw, prices=price_table(ns))
    result = ex.execute(make_invocation(ns, analyst_world))
    assert result.error == "validation_error"


def test_exact_match_policy_unchanged(ns, session, analyst_world):
    cfg = ns.cells.get_cell(session, "analyst-cell").config
    new_cfg = cfg.model_copy(update={"validation_policy": "exact_match"})
    v = ns.cells.edit_cell(session, "analyst-cell", new_cfg, "approver")
    session.flush()
    echo = ns.proto.GatewayResponse(
        text=brief_bytes().decode("utf-8"), model="fake-1",
        prompt_tokens=10, completion_tokens=10, cost_usd=Decimal("0.01"),
    )
    gw = ScriptedGateway([echo])
    ex = ns.ex.PgExecutor(session=session, gateway=gw, prices=price_table(ns))
    result = ex.execute(make_invocation(ns, analyst_world, cell_version=v.version))
    assert result.error is None and result.artifact_id is not None