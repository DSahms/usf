"""Versioned, immutable cell definitions (Slice 9, ADR 0015, no commit)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from usf.domain.errors import ConcurrencyUnsupported, ConfigNotFound, DuplicateName
from usf.storage.models import Agent, Cell, CellVersion


class CellConfig(BaseModel):
    """Validated cell definition. Concurrency must be 1 in Foundation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    purpose: str = Field(min_length=1)
    input_contract: str
    input_schema_version: str
    output_contract: str
    output_schema_version: str
    primary_agent: str = Field(min_length=1)
    bench_agents: list[str] = Field(default_factory=list)
    tool_allowlist: list[str] = Field(default_factory=list)
    timeout_s: int = Field(gt=0)
    max_attempts: int = Field(ge=1)
    concurrency: int = Field(ge=1, default=1)
    budget_tokens: int = Field(gt=0)
    budget_cost_usd: Decimal = Field(gt=0)
    budget_wall_clock_s: int = Field(gt=0)
    validation_policy: str = Field(min_length=1)
    escalation_policy: Literal["pause", "escalate"]

    @model_validator(mode="after")
    def _primary_not_in_bench(self) -> CellConfig:
        if self.primary_agent in self.bench_agents:
            raise ValueError("primary_agent must not appear in bench_agents")
        return self


@dataclass(frozen=True)
class CellVersionView:
    cell_id: uuid.UUID
    name: str
    version: int
    config: CellConfig
    created_by: str
    created_at: datetime


def _view_of(row: CellVersion, name: str) -> CellVersionView:
    cfg = CellConfig.model_validate(row.config)
    return CellVersionView(row.cell_id, name, row.version, cfg, row.created_by, row.created_at)


def _by_name(session: Session, name: str) -> Cell | None:
    return session.scalar(select(Cell).where(Cell.name == name))


def _require_ok(session: Session, config: CellConfig) -> None:
    if config.concurrency > 1:
        raise ConcurrencyUnsupported(
            f"concurrency {config.concurrency} is not supported",
            context={"concurrency": config.concurrency},
        )
    for agent_name in [config.primary_agent, *config.bench_agents]:
        exists = session.scalar(select(Agent.agent_id).where(Agent.name == agent_name))
        if exists is None:
            raise ConfigNotFound(f"agent not found: {agent_name}", context={"name": agent_name})


def _fetch(session: Session, cell: Cell, version: int | None) -> CellVersion:
    stmt = select(CellVersion).where(CellVersion.cell_id == cell.cell_id)
    if version is not None:
        stmt = stmt.where(CellVersion.version == version)
    else:
        stmt = stmt.order_by(CellVersion.version.desc()).limit(1)
    row = session.scalar(stmt)
    if row is None:
        raise ConfigNotFound(
            f"cell {cell.name}@v{version} not found",
            context={"name": cell.name, "version": version},
        )
    return row


def _store(
    session: Session, cell_id: uuid.UUID, ver: int, cfg: CellConfig, actor: str, name: str
) -> CellVersionView:
    dump: dict[str, object] = cfg.model_dump(mode="json")
    session.add(row := CellVersion(cell_id=cell_id, version=ver, config=dump, created_by=actor))
    session.flush()
    return _view_of(row, name)


def create_cell(session: Session, name: str, config: CellConfig, actor: str) -> CellVersionView:
    """Create a cell at version 1 after validating concurrency and agents."""
    _require_ok(session, config)
    if _by_name(session, name) is not None:
        raise DuplicateName(f"cell already exists: {name}", context={"name": name})
    session.add(cell := Cell(name=name))
    session.flush()
    return _store(session, cell.cell_id, 1, config, actor, name)


def edit_cell(session: Session, name: str, config: CellConfig, actor: str) -> CellVersionView:
    """Append version n+1. Existing rows are never updated or deleted."""
    _require_ok(session, config)
    if (cell := _by_name(session, name)) is None:
        raise ConfigNotFound(f"cell not found: {name}", context={"name": name})
    latest = _fetch(session, cell, None)
    return _store(session, cell.cell_id, latest.version + 1, config, actor, name)


def get_cell(session: Session, name: str, version: int | None = None) -> CellVersionView:
    """Return the latest version, or the pinned version when given."""
    if (cell := _by_name(session, name)) is None:
        raise ConfigNotFound(f"cell not found: {name}", context={"name": name})
    return _view_of(_fetch(session, cell, version), name)


def list_cell_versions(session: Session, name: str) -> list[CellVersionView]:
    """List all versions of a cell in ascending version order."""
    if (cell := _by_name(session, name)) is None:
        raise ConfigNotFound(f"cell not found: {name}", context={"name": name})
    stmt = select(CellVersion).where(CellVersion.cell_id == cell.cell_id)
    rows = session.scalars(stmt.order_by(CellVersion.version.asc())).all()
    return [_view_of(row, name) for row in rows]
