"""Bench substitution above the executor (Slice 12).

Three modes: automatic fall-through to bench on primary failure,
admin-directed substitution to a named bench agent, and manual off-bench
invocation producing a variant artifact. Flush only; caller commits.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session
from uuid6 import uuid7

from usf.domain.errors import USFError
from usf.executor import ExecutionResult, Invocation
from usf.executor.executor import PgExecutor
from usf.services import agents, cells
from usf.services.event_writer import PgEventWriter
from usf.storage.models import Event


class NotOnBench(USFError):
    """The named agent is not on the cell's bench."""

    code = "not_on_bench"


class AlreadyOnBench(USFError):
    """The named agent is already on the cell's bench."""

    code = "already_on_bench"


def _now() -> datetime:
    return datetime.now(UTC)


class SubstitutionService:
    """Substitute bench or off-bench agents for one invocation."""

    def __init__(self, executor: PgExecutor, session: Session) -> None:
        self._executor = executor
        self._session = session

    def _emit(
        self,
        project_id: uuid.UUID,
        event_type: str,
        actor: str,
        payload: dict[str, object],
        config_versions: dict[str, object] | None = None,
    ) -> None:
        PgEventWriter(scoped_project_id=project_id).write(
            self._session,
            Event(
                event_id=uuid7(),
                project_id=project_id,
                event_type=event_type,
                event_version=1,
                correlation_id=uuid.uuid4(),
                causation_id=None,
                actor=actor,
                workflow_execution_id=None,
                config_versions=config_versions,
                payload=payload,
                created_at=_now(),
            ),
        )

    def _agent_version(self, agent_name: str) -> int:
        return agents.get_agent(self._session, agent_name).version

    def auto(self, invocation: Invocation) -> ExecutionResult:
        """Run the primary; on failure fall through the bench in order."""
        result = self._executor.execute(invocation)
        if result.error is None:
            return result
        cell = cells.get_cell(self._session, invocation.cell_id, invocation.cell_version)
        previous = cell.config.primary_agent
        for bench_agent in cell.config.bench_agents:
            self._emit(
                invocation.project_id,
                "bench.substituted",
                "system",
                {
                    "from_agent": previous,
                    "to_agent": bench_agent,
                    "reason": "auto_failure",
                    "actor": "system",
                    "parent_invocation_id": str(invocation.invocation_id),
                },
                config_versions={
                    "cell_version": invocation.cell_version,
                    "agent_version": self._agent_version(bench_agent),
                },
            )
            result = self._executor.execute_with_agent(invocation, bench_agent)
            if result.error is None:
                return result
            previous = bench_agent
        return result

    def admin(self, invocation: Invocation, agent_name: str, actor: str) -> ExecutionResult:
        """Run the named bench agent at an admin's direction."""
        cell = cells.get_cell(self._session, invocation.cell_id, invocation.cell_version)
        if agent_name not in cell.config.bench_agents:
            raise NotOnBench(
                f"agent not on bench: {agent_name}", context={"agent_name": agent_name}
            )
        self._emit(
            invocation.project_id,
            "bench.substituted",
            actor,
            {
                "from_agent": cell.config.primary_agent,
                "to_agent": agent_name,
                "reason": "admin_directed",
                "actor": actor,
                "parent_invocation_id": str(invocation.invocation_id),
            },
            config_versions={
                "cell_version": invocation.cell_version,
                "agent_version": self._agent_version(agent_name),
            },
        )
        return self._executor.execute_with_agent(invocation, agent_name)

    def off_bench(self, invocation: Invocation, agent_name: str, actor: str) -> ExecutionResult:
        """Run an off-bench agent, producing a variant artifact."""
        cell = cells.get_cell(self._session, invocation.cell_id, invocation.cell_version)
        if agent_name in cell.config.bench_agents:
            raise AlreadyOnBench(
                f"agent already on bench: {agent_name}",
                context={"agent_name": agent_name},
            )
        variant_type = cell.config.output_contract + ".variant"
        result = self._executor.execute_with_agent(
            invocation, agent_name, artifact_type_override=variant_type
        )
        if result.error is None and result.artifact_id is not None:
            self._emit(
                invocation.project_id,
                "bench.off_bench_variant",
                actor,
                {
                    "agent": agent_name,
                    "actor": actor,
                    "variant_artifact_id": str(result.artifact_id),
                    "parent_invocation_id": str(invocation.invocation_id),
                },
                config_versions={
                    "cell_version": invocation.cell_version,
                    "agent_version": self._agent_version(agent_name),
                },
            )
        return result
