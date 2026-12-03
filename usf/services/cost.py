"""Cost metering with hard cell and agent budgets (Slice 10b, ADR 0014)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from usf.domain.errors import BudgetExceeded, CostUnknown
from usf.gateway.protocol import GatewayRequest, GatewayResponse, ModelGateway
from usf.storage.models import CostRecord
from usf.telemetry import record_cost


@dataclass(frozen=True)
class ModelPrice:
    prompt_usd_per_1k: Decimal
    completion_usd_per_1k: Decimal


@dataclass(frozen=True)
class PriceTable:
    prices: dict[str, ModelPrice]


@dataclass(frozen=True)
class Budget:
    tokens: int
    cost_usd: Decimal


@dataclass(frozen=True)
class CostRecordView:
    cost_record_id: uuid.UUID
    project_id: uuid.UUID
    invocation_id: uuid.UUID
    cell_name: str
    agent_name: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    cost_usd: Decimal
    price_snapshot: dict[str, Any]
    created_at: Any


def _view_of(row: CostRecord) -> CostRecordView:
    cost = row.cost_usd if isinstance(row.cost_usd, Decimal) else Decimal(str(row.cost_usd))
    return CostRecordView(
        cost_record_id=row.cost_record_id,
        project_id=row.project_id,
        invocation_id=row.invocation_id,
        cell_name=row.cell_name,
        agent_name=row.agent_name,
        model=row.model,
        prompt_tokens=row.prompt_tokens,
        completion_tokens=row.completion_tokens,
        cost_usd=cost,
        price_snapshot=dict(row.price_snapshot),
        created_at=row.created_at,
    )


def list_cost_records(session: Session, invocation_id: uuid.UUID) -> list[CostRecordView]:
    """List records for one invocation, oldest first."""
    stmt = select(CostRecord).where(CostRecord.invocation_id == invocation_id)
    rows = session.scalars(
        stmt.order_by(CostRecord.created_at.asc(), CostRecord.cost_record_id.asc())
    ).all()
    return [_view_of(row) for row in rows]


def _sum_cost(rows: list[CostRecord]) -> tuple[int, Decimal]:
    tokens = sum(r.prompt_tokens + r.completion_tokens for r in rows)
    total = Decimal("0")
    for r in rows:
        total += r.cost_usd if isinstance(r.cost_usd, Decimal) else Decimal(str(r.cost_usd))
    return tokens, total


class InvocationMeter:
    """Meter gateway calls against cell and agent budgets for one invocation."""

    def __init__(
        self,
        session: Session,
        project_id: uuid.UUID,
        invocation_id: uuid.UUID,
        cell_name: str,
        cell_budget: Budget,
        prices: PriceTable,
    ) -> None:
        self._session = session
        self.project_id = project_id
        self.invocation_id = invocation_id
        self._cell_name = cell_name
        self._cell_budget = cell_budget
        self._prices = prices

    def _rows(self, agent_name: str | None = None) -> list[CostRecord]:
        stmt = select(CostRecord).where(CostRecord.invocation_id == self.invocation_id)
        if agent_name is not None:
            stmt = stmt.where(CostRecord.agent_name == agent_name)
        return list(self._session.scalars(stmt).all())

    @property
    def cell_tokens(self) -> int:
        """Total tokens spent in this invocation, queried fresh."""
        return _sum_cost(self._rows())[0]

    @property
    def cell_cost_usd(self) -> Decimal:
        """Total cost spent in this invocation, queried fresh."""
        return _sum_cost(self._rows())[1]

    def agent_totals(self, agent_name: str) -> tuple[int, Decimal]:
        """Tokens and cost for one agent in this invocation."""
        return _sum_cost(self._rows(agent_name))

    def _check(self, tokens: int, cost: Decimal, budget: Budget, scope: str) -> None:
        if tokens >= budget.tokens:
            raise BudgetExceeded(
                f"{scope} token budget exceeded",
                context={
                    "scope": scope,
                    "resource": "tokens",
                    "limit": str(budget.tokens),
                    "spent": str(tokens),
                },
            )
        if cost >= budget.cost_usd:
            raise BudgetExceeded(
                f"{scope} cost budget exceeded",
                context={
                    "scope": scope,
                    "resource": "cost",
                    "limit": str(budget.cost_usd),
                    "spent": str(cost),
                },
            )

    def _check_strict(self, tokens: int, cost: Decimal, budget: Budget, scope: str) -> None:
        if tokens > budget.tokens:
            raise BudgetExceeded(
                f"{scope} token budget exceeded",
                context={
                    "scope": scope,
                    "resource": "tokens",
                    "limit": str(budget.tokens),
                    "spent": str(tokens),
                },
            )
        if cost > budget.cost_usd:
            raise BudgetExceeded(
                f"{scope} cost budget exceeded",
                context={
                    "scope": scope,
                    "resource": "cost",
                    "limit": str(budget.cost_usd),
                    "spent": str(cost),
                },
            )

    def call(
        self,
        gateway: ModelGateway,
        request: GatewayRequest,
        agent_name: str,
        agent_budget: Budget,
    ) -> GatewayResponse:
        """Meter one gateway call: pre-check, call, price, record, post-check."""
        cell_tokens, cell_cost = _sum_cost(self._rows())
        self._check(cell_tokens, cell_cost, self._cell_budget, "cell")
        agent_tokens, agent_cost = _sum_cost(self._rows(agent_name))
        self._check(agent_tokens, agent_cost, agent_budget, "agent")
        response = gateway.complete(request)
        if response.cost_usd is not None:
            cost = response.cost_usd
            snapshot: dict[str, Any] = {"source": "gateway", "cost_usd": str(cost)}
        else:
            price = self._prices.prices.get(response.model)
            if price is None:
                raise CostUnknown(
                    f"no price for model: {response.model}",
                    context={"model": response.model},
                )
            cost = Decimal(response.prompt_tokens) * price.prompt_usd_per_1k / Decimal(
                1000
            ) + Decimal(response.completion_tokens) * price.completion_usd_per_1k / Decimal(1000)
            snapshot = {
                "source": "price_table",
                "model": response.model,
                "prompt_usd_per_1k": str(price.prompt_usd_per_1k),
                "completion_usd_per_1k": str(price.completion_usd_per_1k),
            }
        self._session.add(
            CostRecord(
                project_id=self.project_id,
                invocation_id=self.invocation_id,
                cell_name=self._cell_name,
                agent_name=agent_name,
                model=response.model,
                prompt_tokens=response.prompt_tokens,
                completion_tokens=response.completion_tokens,
                cost_usd=cost,
                price_snapshot=snapshot,
            )
        )
        self._session.flush()
        record_cost(
            project_id=str(self.project_id),
            invocation_id=str(self.invocation_id),
            cell=self._cell_name,
            agent=agent_name,
            model=response.model,
            cost_usd=float(cost),
        )
        spent_tokens = response.prompt_tokens + response.completion_tokens
        self._check_strict(cell_tokens + spent_tokens, cell_cost + cost, self._cell_budget, "cell")
        self._check_strict(agent_tokens + spent_tokens, agent_cost + cost, agent_budget, "agent")
        return response
