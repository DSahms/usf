"""Actor registry (Slice 13a, ADR 0016)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from usf.domain.errors import ConfigNotFound, DuplicateName
from usf.storage.models import Actor

_VALID_ROLES = {"administrator", "operator", "customer"}


@dataclass(frozen=True)
class ActorView:
    actor_id: uuid.UUID
    name: str
    role: str
    created_at: datetime


def _view_of(row: Actor) -> ActorView:
    return ActorView(
        actor_id=row.actor_id,
        name=row.name,
        role=row.role,
        created_at=row.created_at,
    )


def create_actor(session: Session, name: str, role: str) -> ActorView:
    """Create an actor with a valid role. Duplicate names raise DuplicateName."""
    if role not in _VALID_ROLES:
        raise ValueError(f"invalid role: {role}")
    if session.scalar(select(Actor).where(Actor.name == name)) is not None:
        raise DuplicateName(f"actor already exists: {name}", context={"name": name})
    row = Actor(name=name, role=role)
    session.add(row)
    session.flush()
    return _view_of(row)


def get_actor(session: Session, name: str) -> ActorView:
    """Return the actor with the given name, or raise ConfigNotFound."""
    row = session.scalar(select(Actor).where(Actor.name == name))
    if row is None:
        raise ConfigNotFound(f"actor not found: {name}", context={"name": name})
    return _view_of(row)


def list_actors(session: Session) -> list[ActorView]:
    """Return all actors."""
    rows = session.scalars(select(Actor)).all()
    return [_view_of(row) for row in rows]
