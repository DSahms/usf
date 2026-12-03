"""Helpers for slice 14 frozen tests (Ruling 30)."""
from __future__ import annotations

import uuid
from decimal import Decimal
from types import SimpleNamespace

from usf.gateway.protocol import GatewayResponse


def new_name(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def agent_cfg(ns, **over):
    base = dict(
        provider="fake", model="fake-1", system_prompt="test agent",
        tool_permissions=[], api_key_ref="FAKE_API_KEY",
        budget_tokens=10000, budget_cost_usd=Decimal("1.50"),
    )
    base.update(over)
    return ns.agents.AgentConfig(**base)


def cell_cfg(ns, primary, **over):
    base = dict(
        purpose="test", input_contract="test.input", input_schema_version="1.0.0",
        output_contract="test.output", output_schema_version="1.0.0",
        primary_agent=primary, bench_agents=[], tool_allowlist=[],
        timeout_s=60, max_attempts=1, concurrency=1,
        budget_tokens=50000, budget_cost_usd=Decimal("5.00"),
        budget_wall_clock_s=300, validation_policy="exact_match",
        escalation_policy="pause",
    )
    base.update(over)
    return ns.cells.CellConfig(**base)


def price_table(ns):
    return ns.cost.PriceTable(prices={
        "fake-1": ns.cost.ModelPrice(
            prompt_usd_per_1k=Decimal("1"), completion_usd_per_1k=Decimal("1"),
        )
    })


class EchoGateway:
    def __init__(self, cost: Decimal = Decimal("0.01")):
        self.cost = cost

    def complete(self, request):
        return GatewayResponse(
            text=request.user_prompt, model=request.model,
            prompt_tokens=10, completion_tokens=10, cost_usd=self.cost,
        )


def make_invocation(ns, world):
    return ns.Invocation(
        invocation_id=uuid.uuid4(),
        project_id=world.project.id,
        cell_id=world.cell,
        cell_version=1,
        input_artifact_id=world.input.artifact_id,
    )