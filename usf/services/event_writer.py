"""Transactional event writer. Caller owns transactions (CONVENTIONS.md)."""

from __future__ import annotations

import uuid
from typing import Protocol

from sqlalchemy.orm import Session

from usf.domain.errors import USFError
from usf.storage.models import Event, Outbox


class CrossProjectViolation(USFError):
    """Raised when a writer is asked to write another project's event."""

    code = "cross_project_denied"


class EventWriter(Protocol):
    """Protocol for transactional event writers."""

    def write(self, session: Session, event: Event) -> None: ...


class PgEventWriter(EventWriter):
    """Postgres event writer scoped to a single project (ADR 0010)."""

    def __init__(self, scoped_project_id: uuid.UUID) -> None:
        self.scoped_project_id = scoped_project_id

    def write(self, session: Session, event: Event) -> None:
        """Add the event and its outbox row; flush only, caller commits."""
        if event.project_id != self.scoped_project_id:
            raise CrossProjectViolation(
                "event project does not match writer scope",
                context={
                    "event_project_id": str(event.project_id),
                    "scoped_project_id": str(self.scoped_project_id),
                },
            )
        session.add(event)
        session.add(
            Outbox(
                event_id=event.event_id,
                payload=event.payload,
                created_at=event.created_at,
                processed_at=None,
            )
        )
        session.flush()
