"""Helpers for slice 15 frozen tests (Ruling 32)."""
from __future__ import annotations

import uuid
from decimal import Decimal
from types import SimpleNamespace

from usf.gateway.protocol import GatewayResponse
from usf.storage.repositories import projects as projects_repo


def new_name(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def make_project(ns, session):
    return projects_repo.create(session, name=new_name("proj"), phase="intake")


def make_intake_artifact(ns, session, project_id, content=b"brief"):
    return ns.Artifacts().register(
        session, project_id=project_id, type="intake",
        schema_version="1.0.0", content=content, parents=[], creator="approver",
    )


def two_worlds(ns, session):
    p1 = make_project(ns, session)
    p2 = make_project(ns, session)
    a1 = make_intake_artifact(ns, session, p1.id, b"world-one")
    a2 = make_intake_artifact(ns, session, p2.id, b"world-two")
    session.flush()
    return SimpleNamespace(p1=p1, p2=p2, a1=a1, a2=a2)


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


def setup_executable_world(ns, session):
    p = make_project(ns, session)
    a_name = new_name("agent")
    c_name = new_name("cell")
    ns.agents.create_agent(session, a_name, agent_cfg(ns), "approver")
    ns.cells.create_cell(session, c_name, cell_cfg(ns, a_name), "approver")
    inp = make_intake_artifact(ns, session, p.id, b"hello")
    session.flush()
    return SimpleNamespace(project=p, agent=a_name, cell=c_name, input=inp)


def make_invocation(ns, world):
    return ns.Invocation(
        invocation_id=uuid.uuid4(),
        project_id=world.project.id,
        cell_id=world.cell,
        cell_version=1,
        input_artifact_id=world.input.artifact_id,
    )