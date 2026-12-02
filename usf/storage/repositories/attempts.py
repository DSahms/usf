"""Repository for AttemptHistory rows.

Caller owns transactions (CONVENTIONS.md): every function flushes only.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from usf.storage.models import AttemptHistory


def add(
    session: Session,
    invocation_id: uuid.UUID,
    project_id: uuid.UUID,
    cell_name: str,
    agent_name: str,
    attempt_number: int,
    started_at: datetime,
    outcome: str = "started",
    ended_at: datetime | None = None,
    error_code: str | None = None,
    error_message: str | None = None,
) -> AttemptHistory:
    """Insert an AttemptHistory row and return it (flush only; caller commits)."""
    row = AttemptHistory(
        invocation_id=invocation_id,
        project_id=project_id,
        cell_name=cell_name,
        agent_name=agent_name,
        attempt_number=attempt_number,
        started_at=started_at,
        ended_at=ended_at,
        outcome=outcome,
        error_code=error_code,
        error_message=error_message,
    )
    session.add(row)
    session.flush()
    return row


def list_by_invocation(session: Session, invocation_id: uuid.UUID) -> list[AttemptHistory]:
    """Return attempt rows for ``invocation_id`` in attempt-number order."""
    return list(
        session.execute(
            select(AttemptHistory)
            .where(AttemptHistory.invocation_id == invocation_id)
            .order_by(AttemptHistory.attempt_number.asc())
        )
        .scalars()
        .all()
    )
