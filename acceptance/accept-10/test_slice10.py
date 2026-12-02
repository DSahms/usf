"""Frozen acceptance tests for slice 10: model gateway + fakes (10a), cost + budgets (10b)."""
from __future__ import annotations

import uuid
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy import text


@pytest.fixture
def ns() -> SimpleNamespace:
    from usf.domain import errors
    from usf.gateway import fakes, litellm_adapter, protocol
    from usf.services import cost

    return SimpleNamespace(errors=errors, fakes=fakes, adapter=litellm_adapter,
                           proto=protocol, cost=cost)


@pytest.fixture(autouse=True)
def _api_key(monkeypatch):
    monkeypatch.setenv("FAKE_API_KEY", "test-key-value")


def req(ns, **over):
    base = dict(model="fake-1", system_prompt="sys", user_prompt="hello world",
                api_key_ref="FAKE_API_KEY", max_tokens=100)
    base.update(over)
    return ns.proto.GatewayRequest(**base)


class Recorder:
    """OpenAI-style completion function that records its kwargs."""

    def __init__(self):
        self.kwargs = None

    def __call__(self, **kwargs):
        self.kwargs = kwargs
        return {
            "choices": [{"message": {"content": "fake-c:" + kwargs["messages"][-1]["content"]}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 20},
        }


def gateways(ns):
    return [
        ns.fakes.FakeGatewayA(),
        ns.fakes.FakeGatewayB(),
        ns.adapter.LiteLLMGateway(completion_fn=Recorder()),
    ]


# ---- 10a: gateway conformance ------------------------------------------

@pytest.mark.parametrize("idx", [0, 1, 2])
def test_conformance_normalized_response(ns, idx):
    gw = gateways(ns)[idx]
    assert isinstance(gw, ns.proto.ModelGateway)
    r = gw.complete(req(ns))
    assert isinstance(r, ns.proto.GatewayResponse)
    assert isinstance(r.text, str) and r.text
    assert r.model == "fake-1"
    assert isinstance(r.prompt_tokens, int) and r.prompt_tokens >= 0
    assert isinstance(r.completion_tokens, int) and r.completion_tokens >= 0
    assert r.cost_usd is None or isinstance(r.cost_usd, Decimal)


@pytest.mark.parametrize("idx", [0, 1, 2])
def test_conformance_deterministic(ns, idx):
    gw = gateways(ns)[idx]
    a, b = gw.complete(req(ns)), gw.complete(req(ns))
    assert a == b


def test_fakes_have_different_wire_shapes(ns):
    a, b = ns.fakes.FakeGatewayA(), ns.fakes.FakeGatewayB()
    a.complete(req(ns))
    b.complete(req(ns))
    assert set(a.last_raw) != set(b.last_raw)


def test_fake_a_reports_cost_fake_b_does_not(ns):
    assert ns.fakes.FakeGatewayA().complete(req(ns)).cost_usd == Decimal("0.01")
    assert ns.fakes.FakeGatewayB().complete(req(ns)).cost_usd is None


def test_fakes_count_calls_and_honor_token_args(ns):
    a = ns.fakes.FakeGatewayA(prompt_tokens=3, completion_tokens=4, price_usd=Decimal("0.5"))
    r = a.complete(req(ns))
    assert (r.prompt_tokens, r.completion_tokens, r.cost_usd) == (3, 4, Decimal("0.5"))
    assert a.calls == 1
    b = ns.fakes.FakeGatewayB(prompt_tokens=5, completion_tokens=6)
    r = b.complete(req(ns))
    assert (r.prompt_tokens, r.completion_tokens) == (5, 6) and b.calls == 1


def test_litellm_adapter_passes_request_through(ns):
    rec = Recorder()
    ns.adapter.LiteLLMGateway(completion_fn=rec).complete(req(ns, max_tokens=77))
    k = rec.kwargs
    assert k["model"] == "fake-1" and k["max_tokens"] == 77
    assert k["api_key"] == "test-key-value"
    assert k["messages"] == [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "hello world"},
    ]


def test_litellm_adapter_live_disabled_without_flag(ns, monkeypatch):
    monkeypatch.delenv("USF_LIVE_SMOKE", raising=False)
    with pytest.raises(ns.errors.LiveDisabled) as e:
        ns.adapter.LiteLLMGateway().complete(req(ns))
    assert e.value.code == "live_disabled"


def test_litellm_adapter_missing_api_key(ns, monkeypatch):
    monkeypatch.delenv("FAKE_API_KEY")
    with pytest.raises(ns.errors.MissingApiKey) as e:
        ns.adapter.LiteLLMGateway(completion_fn=Recorder()).complete(req(ns))
    assert e.value.code == "missing_api_key"
    assert "test-key-value" not in str(e.value.context)


def test_litellm_adapter_malformed_response(ns):
    gw = ns.adapter.LiteLLMGateway(completion_fn=lambda **kw: {})
    with pytest.raises(ns.errors.GatewayError) as e:
        gw.complete(req(ns))
    assert e.value.code == "gateway_error"


# ---- 10b: cost metering --------------------------------------------------

def budget(ns, tokens=1000, cost="10"):
    return ns.cost.Budget(tokens=tokens, cost_usd=Decimal(cost))


def prices(ns, **table):
    return ns.cost.PriceTable(prices=dict(table))


def meter(ns, session, cell_tokens=1000, cell_cost="10", table=None, inv=None, proj=None):
    return ns.cost.InvocationMeter(
        session, proj or uuid.uuid4(), inv or uuid.uuid4(), "cell-x",
        budget(ns, cell_tokens, cell_cost), table or prices(ns),
    )


def test_cost_records_columns(ns, session):
    cols = {r[0] for r in session.execute(text(
        "SELECT column_name FROM information_schema.columns WHERE table_name = 'cost_records'"
    ))}
    assert cols == {
        "cost_record_id", "project_id", "invocation_id", "cell_name", "agent_name",
        "model", "prompt_tokens", "completion_tokens", "cost_usd", "price_snapshot",
        "created_at",
    }


def test_gateway_priced_call_is_recorded(ns, session):
    m = meter(ns, session, table=prices(ns, **{"fake-1": ns.cost.ModelPrice(
        prompt_usd_per_1k=Decimal("9"), completion_usd_per_1k=Decimal("9"))}))
    resp = m.call(ns.fakes.FakeGatewayA(), req(ns), "agent-1", budget(ns))
    assert resp.cost_usd == Decimal("0.01")
    (rec,) = ns.cost.list_cost_records(session, m.invocation_id)
    assert rec.project_id == m.project_id and rec.invocation_id == m.invocation_id
    assert (rec.cell_name, rec.agent_name, rec.model) == ("cell-x", "agent-1", "fake-1")
    assert (rec.prompt_tokens, rec.completion_tokens) == (10, 20)
    assert rec.cost_usd == Decimal("0.01")
    assert rec.price_snapshot["source"] == "gateway"


def test_price_table_fallback_and_snapshot(ns, session):
    table = prices(ns, **{"fake-1": ns.cost.ModelPrice(
        prompt_usd_per_1k=Decimal("1.00"), completion_usd_per_1k=Decimal("2.00"))})
    m = meter(ns, session, table=table)
    m.call(ns.fakes.FakeGatewayB(), req(ns), "agent-1", budget(ns))
    (rec,) = ns.cost.list_cost_records(session, m.invocation_id)
    assert rec.cost_usd == Decimal("0.05")
    snap = rec.price_snapshot
    assert snap["source"] == "price_table" and snap["model"] == "fake-1"
    assert snap["prompt_usd_per_1k"] == "1.00" and snap["completion_usd_per_1k"] == "2.00"


def test_snapshot_is_immutable_when_prices_change(ns, session):
    inv, proj = uuid.uuid4(), uuid.uuid4()
    t1 = prices(ns, **{"fake-1": ns.cost.ModelPrice(Decimal("1.00"), Decimal("2.00"))})
    t2 = prices(ns, **{"fake-1": ns.cost.ModelPrice(Decimal("9.00"), Decimal("9.00"))})
    meter(ns, session, table=t1, inv=inv, proj=proj).call(
        ns.fakes.FakeGatewayB(), req(ns), "agent-1", budget(ns))
    before = ns.cost.list_cost_records(session, inv)[0]
    meter(ns, session, table=t2, inv=inv, proj=proj).call(
        ns.fakes.FakeGatewayB(), req(ns), "agent-1", budget(ns))
    recs = ns.cost.list_cost_records(session, inv)
    assert len(recs) == 2
    assert recs[0].price_snapshot == before.price_snapshot and recs[0].cost_usd == Decimal("0.05")
    assert recs[1].cost_usd == Decimal("0.27")


def test_unknown_cost_fails_closed(ns, session):
    m = meter(ns, session)
    with pytest.raises(ns.errors.CostUnknown) as e:
        m.call(ns.fakes.FakeGatewayB(), req(ns), "agent-1", budget(ns))
    assert e.value.code == "cost_unknown"
    assert ns.cost.list_cost_records(session, m.invocation_id) == []


def test_totals_accumulate(ns, session):
    m = meter(ns, session)
    gw = ns.fakes.FakeGatewayA()
    m.call(gw, req(ns), "agent-1", budget(ns))
    m.call(gw, req(ns), "agent-1", budget(ns))
    assert m.cell_tokens == 60 and m.cell_cost_usd == Decimal("0.02")
    assert m.agent_totals("agent-1") == (60, Decimal("0.02"))
    assert m.agent_totals("nobody") == (0, Decimal("0"))


def test_cell_token_budget_blocks_and_records_breach(ns, session):
    m = meter(ns, session, cell_tokens=50)
    gw = ns.fakes.FakeGatewayA()
    m.call(gw, req(ns), "agent-1", budget(ns))
    with pytest.raises(ns.errors.BudgetExceeded) as e:
        m.call(gw, req(ns), "agent-1", budget(ns))
    assert e.value.code == "budget_exceeded" and e.value.context["scope"] == "cell"
    assert len(ns.cost.list_cost_records(session, m.invocation_id)) == 2
    with pytest.raises(ns.errors.BudgetExceeded):
        m.call(gw, req(ns), "agent-1", budget(ns))
    assert gw.calls == 2
    assert len(ns.cost.list_cost_records(session, m.invocation_id)) == 2


def test_agent_cost_budget_enforced(ns, session):
    m = meter(ns, session)
    gw = ns.fakes.FakeGatewayA()
    ab = budget(ns, tokens=10000, cost="0.015")
    m.call(gw, req(ns), "agent-1", ab)
    with pytest.raises(ns.errors.BudgetExceeded) as e:
        m.call(gw, req(ns), "agent-1", ab)
    assert e.value.context["scope"] == "agent"
    assert len(ns.cost.list_cost_records(session, m.invocation_id)) == 2


def test_cell_scope_reported_when_both_exceeded(ns, session):
    m = meter(ns, session, cell_tokens=50)
    gw = ns.fakes.FakeGatewayA()
    ab = budget(ns, tokens=50)
    m.call(gw, req(ns), "agent-1", ab)
    with pytest.raises(ns.errors.BudgetExceeded) as e:
        m.call(gw, req(ns), "agent-1", ab)
    assert e.value.context["scope"] == "cell"


def test_spending_exactly_the_budget_is_allowed(ns, session):
    m = meter(ns, session, cell_tokens=60)
    gw = ns.fakes.FakeGatewayA()
    m.call(gw, req(ns), "agent-1", budget(ns))
    m.call(gw, req(ns), "agent-1", budget(ns))
    with pytest.raises(ns.errors.BudgetExceeded):
        m.call(gw, req(ns), "agent-1", budget(ns))
    assert gw.calls == 2


def test_retries_share_budget_across_meters(ns, session):
    inv, proj = uuid.uuid4(), uuid.uuid4()
    gw = ns.fakes.FakeGatewayA()
    meter(ns, session, cell_tokens=50, inv=inv, proj=proj).call(gw, req(ns), "a", budget(ns))
    m2 = meter(ns, session, cell_tokens=50, inv=inv, proj=proj)
    assert m2.cell_tokens == 30
    with pytest.raises(ns.errors.BudgetExceeded):
        m2.call(gw, req(ns), "a", budget(ns))
    assert len(ns.cost.list_cost_records(session, inv)) == 2


def test_agents_have_separate_budgets_but_share_the_cell(ns, session):
    m = meter(ns, session)
    gw = ns.fakes.FakeGatewayA()
    ab = budget(ns, tokens=40)
    m.call(gw, req(ns), "agent-1", ab)
    m.call(gw, req(ns), "agent-2", ab)
    assert m.agent_totals("agent-1")[0] == 30 and m.agent_totals("agent-2")[0] == 30
    assert m.cell_tokens == 60


def test_services_do_not_commit(ns, session):
    m = meter(ns, session)
    m.call(ns.fakes.FakeGatewayA(), req(ns), "agent-1", budget(ns))
    session.rollback()
    assert ns.cost.list_cost_records(session, m.invocation_id) == []