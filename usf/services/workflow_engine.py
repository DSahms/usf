"""Durable workflow engine: domain FSM wrapped in transactional executions.

Slice 5. The :class:`WorkflowEngine` protocol freezes at slice 7.5 (ADR 0009);
:class:`PgWorkflowEngine` is the PostgreSQL reference implementation (ADR 0004).

Transaction ownership (CONVENTIONS.md): ``start``, ``query``, ``cancel`` and
``get_history`` take the caller's ``Session`` and never commit. ``signal``
carries no session in the frozen accept-05 signature, so it opens its own
session and commits it; see the slice report for the deviation note.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

import uuid6
from sqlalchemy import select
from sqlalchemy.orm import Session

from usf.domain.errors import USFError
from usf.domain.fsm import TransitionContext, load_transitions, try_transition
from usf.domain.phases import Phase
from usf.services.event_writer import PgEventWriter
from usf.services.idempotency import get_or_execute, key_hash
from usf.storage.db import session_scope
from usf.storage.models import Event, IdempotencyKey, WorkflowExecution

REPO_ROOT = Path(__file__).resolve().parents[2]
TRANSITIONS_PATH = REPO_ROOT / "transitions.yaml"

OPERATION_TYPE = "workflow.signal"


@dataclass
class ExecutionSnapshot:
    """Point-in-time view of one workflow execution."""

    execution_id: uuid.UUID
    project_id: uuid.UUID
    current_phase: Phase
    status: str
    created_at: datetime
    updated_at: datetime


@dataclass
class SignalResult:
    """Outcome of driving one signal through the FSM."""

    ok: bool
    current_phase: Phase | None
    reason_code: str | None
    transition_id: str | None


@dataclass
class HistoryEntry:
    """One applied ``workflow.transitioned`` event, oldest first."""

    event_id: uuid.UUID
    at: datetime
    transition_id: str
    from_phase: Phase
    to_phase: Phase
    actor_id: str


class _SignalRejected(USFError):
    """Control flow: the transition failed, so no idempotency row is stored."""

    code = "signal_rejected"


class WorkflowEngine(Protocol):
    """Durable execution driver over the domain FSM. Frozen at slice 7.5."""

    def start(self, session: Session, project_id: uuid.UUID) -> ExecutionSnapshot: ...
    def signal(
        self, execution_id: uuid.UUID, signal_name: str, payload: dict[str, Any]
    ) -> SignalResult: ...
    def query(self, session: Session, execution_id: uuid.UUID) -> ExecutionSnapshot: ...
    def cancel(self, session: Session, execution_id: uuid.UUID) -> None: ...
    def get_history(self, session: Session, execution_id: uuid.UUID) -> list[HistoryEntry]: ...


def _snapshot_of(row: WorkflowExecution) -> ExecutionSnapshot:
    return ExecutionSnapshot(
        execution_id=row.execution_id,
        project_id=row.project_id,
        current_phase=Phase(row.current_phase),
        status=row.status,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _emit(
    session: Session,
    project_id: uuid.UUID,
    execution_id: uuid.UUID,
    event_type: str,
    actor: str,
    payload: dict[str, object],
) -> None:
    now = datetime.now(UTC)
    writer = PgEventWriter(scoped_project_id=project_id)
    writer.write(
        session,
        Event(
            event_id=uuid6.uuid7(),
            project_id=project_id,
            event_type=event_type,
            event_version=1,
            correlation_id=uuid6.uuid7(),
            causation_id=None,
            actor=actor,
            workflow_execution_id=execution_id,
            config_versions=None,
            payload=payload,
            created_at=now,
        ),
    )


def _history_rows(session: Session, execution_id: uuid.UUID) -> list[Event]:
    return list(
        session.execute(
            select(Event)
            .where(
                Event.workflow_execution_id == execution_id,
                Event.event_type == "workflow.transitioned",
            )
            .order_by(Event.created_at.asc())
        )
        .scalars()
        .all()
    )


def _ok_result(stored: Any) -> SignalResult:
    """Build a success result from a persisted (or freshly produced) row."""
    assert isinstance(stored, dict)
    return SignalResult(
        ok=True,
        current_phase=Phase(str(stored["current_phase"])),
        reason_code=None,
        transition_id=str(stored["transition_id"]),
    )


class PgWorkflowEngine(WorkflowEngine):
    """PostgreSQL reference implementation of :class:`WorkflowEngine`."""

    def start(self, session: Session, project_id: uuid.UUID) -> ExecutionSnapshot:
        now = datetime.now(UTC)
        row = WorkflowExecution(
            execution_id=uuid6.uuid7(),
            project_id=project_id,
            current_phase=Phase.INTAKE.value,
            status="running",
            created_at=now,
            updated_at=now,
        )
        session.add(row)
        session.flush()
        _emit(
            session,
            project_id,
            row.execution_id,
            "execution.started",
            "system",
            {
                "execution_id": str(row.execution_id),
                "project_id": str(project_id),
                "phase": Phase.INTAKE.value,
                "status": "running",
            },
        )
        session.flush()
        return _snapshot_of(row)

    def signal(
        self, execution_id: uuid.UUID, signal_name: str, payload: dict[str, Any]
    ) -> SignalResult:
        with session_scope() as session:
            row = session.get(WorkflowExecution, execution_id)
            if row is None:
                raise ValueError(f"workflow execution not found: {execution_id}")
            project_id = row.project_id
            current = Phase(row.current_phase)
            natural_key = hashlib.sha256(
                f"{signal_name}|{json.dumps(payload, sort_keys=True)}".encode()
            ).hexdigest()
            digest = key_hash(project_id, OPERATION_TYPE, natural_key)
            # Replay a cached success only when the execution is still in the
            # phase that success produced. If the state moved on (e.g. cancel),
            # the FSM must re-evaluate the signal against the current phase:
            # frozen test_6 requires post-cancel signals to fail instead of
            # replaying the stale success, while test_4 requires an unchanged
            # retry to replay without emitting a second event.
            existing = session.get(IdempotencyKey, digest)
            if existing is None:
                try:
                    stored = get_or_execute(
                        session,
                        digest,
                        project_id,
                        OPERATION_TYPE,
                        natural_key,
                        lambda: self._apply_signal(
                            session, project_id, row, signal_name, payload, current
                        ),
                    )
                except _SignalRejected as rejected:
                    return SignalResult(
                        ok=False,
                        current_phase=current,
                        reason_code=rejected.message,
                        transition_id=None,
                    )
                return _ok_result(stored)
            cached = existing.result_json
            if isinstance(cached, dict) and cached.get("current_phase") == current.value:
                return _ok_result(cached)
            try:
                outcome = self._apply_signal(
                    session, project_id, row, signal_name, payload, current
                )
            except _SignalRejected as rejected:
                return SignalResult(
                    ok=False,
                    current_phase=current,
                    reason_code=rejected.message,
                    transition_id=None,
                )
            existing.result_json = outcome
            session.flush()
            return _ok_result(outcome)

    def _apply_signal(
        self,
        session: Session,
        project_id: uuid.UUID,
        row: WorkflowExecution,
        signal_name: str,
        payload: dict[str, Any],
        current: Phase,
    ) -> dict[str, object]:
        """Run the FSM transition and persist its effects; raise when rejected.

        Raising (instead of returning a failure) keeps failed signals out of
        the idempotency table, so they stay retryable.
        """
        table = load_transitions(TRANSITIONS_PATH)
        ctx = TransitionContext(
            actor_role=payload.get("actor_role", "system"),
            actor_id=payload.get("actor_id", "system"),
            guard_results=payload.get("guard_results", {}),
        )
        result = try_transition(table, current, signal_name, ctx)
        if not result.ok:
            raise _SignalRejected(result.reason_code or "invalid_transition")
        new_phase = result.new_phase
        if new_phase is None:
            # "$previous_phase" resume target: the caller resolves it from
            # event history (fsm.try_transition contract).
            history = _history_rows(session, row.execution_id)
            if not history:
                raise _SignalRejected("invalid_transition")
            last = history[-1].payload
            new_phase = Phase(str(last["to_phase"]))
        actor_id = str(payload.get("actor_id", "system"))
        row.current_phase = new_phase.value
        row.updated_at = datetime.now(UTC)
        _emit(
            session,
            project_id,
            row.execution_id,
            "workflow.transitioned",
            actor_id,
            {
                "from_phase": current.value,
                "to_phase": new_phase.value,
                "transition_id": signal_name,
                "actor_id": actor_id,
            },
        )
        session.flush()
        return {
            "ok": True,
            "current_phase": new_phase.value,
            "reason_code": None,
            "transition_id": signal_name,
        }

    def query(self, session: Session, execution_id: uuid.UUID) -> ExecutionSnapshot:
        row = session.get(WorkflowExecution, execution_id)
        if row is None:
            raise ValueError(f"workflow execution not found: {execution_id}")
        return _snapshot_of(row)

    def cancel(self, session: Session, execution_id: uuid.UUID) -> None:
        row = session.get(WorkflowExecution, execution_id)
        if row is None:
            raise ValueError(f"workflow execution not found: {execution_id}")
        current = Phase(row.current_phase)
        table = load_transitions(TRANSITIONS_PATH)
        ctx = TransitionContext(actor_role="administrator", actor_id="system")
        result = try_transition(table, current, "any_to_cancelled", ctx)
        if not result.ok or result.new_phase is None:
            raise ValueError(
                f"cannot cancel execution {execution_id} "
                f"from phase {current.value}: {result.reason_code}"
            )
        row.current_phase = result.new_phase.value
        row.status = "cancelled"
        row.updated_at = datetime.now(UTC)
        _emit(
            session,
            row.project_id,
            row.execution_id,
            "execution.cancelled",
            "system",
            {
                "execution_id": str(row.execution_id),
                "from_phase": current.value,
                "to_phase": result.new_phase.value,
                "transition_id": "any_to_cancelled",
            },
        )
        session.flush()

    def get_history(self, session: Session, execution_id: uuid.UUID) -> list[HistoryEntry]:
        return [
            HistoryEntry(
                event_id=event.event_id,
                at=event.created_at,
                transition_id=str(event.payload["transition_id"]),
                from_phase=Phase(str(event.payload["from_phase"])),
                to_phase=Phase(str(event.payload["to_phase"])),
                actor_id=str(event.payload["actor_id"]),
            )
            for event in _history_rows(session, execution_id)
        ]
