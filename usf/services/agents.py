"""Versioned, immutable agent config (Slice 9, GLOBAL, no commit)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from usf.domain.errors import ConfigNotFound, DuplicateName
from usf.storage.models import Agent, AgentVersion


class AgentConfig(BaseModel):
    """Validated agent config. Only the env-var NAME is stored."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: str = Field(min_length=1)
    model: str = Field(min_length=1)
    base_url: str | None = None
    system_prompt: str = Field(min_length=1)
    tool_permissions: list[str] = Field(default_factory=list)
    api_key_ref: str = Field(pattern=r"^[A-Z][A-Z0-9_]*$")
    budget_tokens: int = Field(gt=0)
    budget_cost_usd: Decimal = Field(gt=0)


@dataclass(frozen=True)
class AgentVersionView:
    agent_id: uuid.UUID
    name: str
    version: int
    config: AgentConfig
    created_by: str
    created_at: datetime


def _view_of(row: AgentVersion, name: str) -> AgentVersionView:
    cfg = AgentConfig.model_validate(row.config)
    return AgentVersionView(row.agent_id, name, row.version, cfg, row.created_by, row.created_at)


def _by_name(session: Session, name: str) -> Agent | None:
    return session.scalar(select(Agent).where(Agent.name == name))


def _fetch(session: Session, agent: Agent, version: int | None) -> AgentVersion:
    stmt = select(AgentVersion).where(AgentVersion.agent_id == agent.agent_id)
    if version is not None:
        stmt = stmt.where(AgentVersion.version == version)
    else:
        stmt = stmt.order_by(AgentVersion.version.desc()).limit(1)
    row = session.scalar(stmt)
    if row is None:
        raise ConfigNotFound(
            f"agent {agent.name}@v{version} not found",
            context={"name": agent.name, "version": version},
        )
    return row


def _store(
    session: Session, agent_id: uuid.UUID, ver: int, cfg: AgentConfig, actor: str, name: str
) -> AgentVersionView:
    dump: dict[str, object] = cfg.model_dump(mode="json")
    session.add(row := AgentVersion(agent_id=agent_id, version=ver, config=dump, created_by=actor))
    session.flush()
    return _view_of(row, name)


def create_agent(session: Session, name: str, config: AgentConfig, actor: str) -> AgentVersionView:
    """Create an agent at version 1. Duplicate names raise DuplicateName."""
    if _by_name(session, name) is not None:
        raise DuplicateName(f"agent already exists: {name}", context={"name": name})
    session.add(agent := Agent(name=name))
    session.flush()
    return _store(session, agent.agent_id, 1, config, actor, name)


def edit_agent(session: Session, name: str, config: AgentConfig, actor: str) -> AgentVersionView:
    """Append version n+1. Existing rows are never updated or deleted."""
    if (agent := _by_name(session, name)) is None:
        raise ConfigNotFound(f"agent not found: {name}", context={"name": name})
    latest = _fetch(session, agent, None)
    return _store(session, agent.agent_id, latest.version + 1, config, actor, name)


def get_agent(session: Session, name: str, version: int | None = None) -> AgentVersionView:
    """Return the latest version, or the pinned version when given."""
    if (agent := _by_name(session, name)) is None:
        raise ConfigNotFound(f"agent not found: {name}", context={"name": name})
    return _view_of(_fetch(session, agent, version), name)


def list_agent_versions(session: Session, name: str) -> list[AgentVersionView]:
    """List all versions of an agent in ascending version order."""
    if (agent := _by_name(session, name)) is None:
        raise ConfigNotFound(f"agent not found: {name}", context={"name": name})
    stmt = select(AgentVersion).where(AgentVersion.agent_id == agent.agent_id)
    rows = session.scalars(stmt.order_by(AgentVersion.version.asc())).all()
    return [_view_of(row, name) for row in rows]
