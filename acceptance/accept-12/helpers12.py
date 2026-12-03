"""Helpers for slice 12 frozen tests (Ruling 22). Not itself a test."""
from __future__ import annotations

import uuid
from decimal import Decimal
from types import SimpleNamespace

from usf.gateway.protocol import GatewayResponse


def new_name(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def agent_cfg(ns: SimpleNamespace, **over):
    base = dict(
        provider="fake", model="fake-1", system_prompt="test agent prompt",
        tool_permissions=[], api_key_ref="FAKE_API_KEY",
        budget_tokens=10000, budget_cost_usd=Decimal("1.50"),
    )
    base.update(over)
    return ns.agents.AgentConfig(**base)


def cell_cfg(ns: SimpleNamespace, primary: str, bench=None, **over):
    base = dict(
        purpose="test cell", input_contract="test.input", input_schema_version="1.0.0",
        output_contract="test.output", output_schema_version="1.0.0",
        primary_agent=primary, bench_agents=list(bench or []), tool_allowlist=[],
        timeout_s=60, max_attempts=3, concurrency=1,
        budget_tokens=50000, budget_cost_usd=Decimal("5.00"),
        budget_wall_clock_s=300, validation_policy="exact_match",
        escalation_policy="pause",
    )
    base.update(over)
    return ns.cells.CellConfig(**base)


def price_table(ns: SimpleNamespace, model: str = "fake-1",
                p: Decimal = Decimal("1"), c: Decimal = Decimal("1")):
    return ns.cost.PriceTable(prices={
        model: ns.cost.ModelPrice(prompt_usd_per_1k=p, completion_usd_per_1k=c)
    })


def make_invocation(ns: SimpleNamespace, world: SimpleNamespace, **over):
    base = dict(
        invocation_id=uuid.uuid4(),
        project_id=world.project.id,
        cell_id=world.cell,
        cell_version=1,
        input_artifact_id=world.input.artifact_id,
    )
    base.update(over)
    return ns.Invocation(**base)


class EchoGateway:
    def __init__(self, prompt_tokens: int = 10, cost: Decimal = Decimal("0.01")):
        self.prompt_tokens = prompt_tokens
        self.cost = cost
        self.calls = 0

    def complete(self, request):
        self.calls += 1
        return GatewayResponse(
            text=request.user_prompt, model=request.model,
            prompt_tokens=self.prompt_tokens,
            completion_tokens=len(request.user_prompt), cost_usd=self.cost,
        )


class WrongGateway:
    def __init__(self, prompt_tokens: int = 10, cost: Decimal = Decimal("0.01")):
        self.prompt_tokens = prompt_tokens
        self.cost = cost
        self.calls = 0

    def complete(self, request):
        self.calls += 1
        return GatewayResponse(
            text="WRONG", model=request.model,
            prompt_tokens=self.prompt_tokens, completion_tokens=5, cost_usd=self.cost,
        )


class SequencedGateway:
    def __init__(self, behaviors):
        self.behaviors = list(behaviors)
        self.calls = 0

    def complete(self, request):
        b = self.behaviors[self.calls]
        self.calls += 1
        if isinstance(b, BaseException):
            raise b
        return b