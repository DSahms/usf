"""Postgres cell executor (Slice 11a/11b/11c, ADR 0015: strictly serialized)."""

from __future__ import annotations

import concurrent.futures
import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session
from uuid6 import uuid7

from usf.domain.errors import BudgetExceeded
from usf.executor import ExecutionResult, Invocation
from usf.executor.context import assemble_user_prompt
from usf.executor.policies import PolicyContext
from usf.executor.policies import check as check_policy
from usf.executor.retry import TimeoutGateway
from usf.gateway.protocol import GatewayRequest, ModelGateway
from usf.services import agents, cells, cost
from usf.services.artifacts import PgArtifactStore
from usf.services.event_writer import PgEventWriter
from usf.storage.cas import CasStore
from usf.storage.models import Event
from usf.storage.repositories import attempts
from usf.telemetry import span


def _now() -> datetime:
    return datetime.now(UTC)


class PgExecutor:
    """Drive one cell invocation to completion. Flush only; caller commits."""

    def __init__(
        self,
        session: Session,
        gateway: ModelGateway,
        prices: cost.PriceTable,
        cas: CasStore | None = None,
    ) -> None:
        self._session = session
        self._gateway = gateway
        self._prices = prices
        self._store = PgArtifactStore(cas)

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

    def execute(self, invocation: Invocation) -> ExecutionResult:
        """Execute one invocation against the cell's primary agent."""
        session = self._session
        cell = cells.get_cell(session, invocation.cell_id, invocation.cell_version)
        return self.execute_with_agent(invocation, cell.config.primary_agent)

    def execute_with_agent(
        self,
        invocation: Invocation,
        agent_name: str,
        artifact_type_override: str | None = None,
    ) -> ExecutionResult:
        """Execute one invocation against the named agent."""
        session = self._session
        cell = cells.get_cell(session, invocation.cell_id, invocation.cell_version)
        agent = agents.get_agent(session, agent_name)
        with span(
            "executor.execute",
            {
                "project_id": str(invocation.project_id),
                "invocation_id": str(invocation.invocation_id),
                "cell": cell.name,
                "cell_version": invocation.cell_version,
                "agent": agent_name,
            },
        ):
            creator = f"agent:{agent_name}"
            self._emit(
                invocation.project_id,
                "invocation.started",
                creator,
                {"invocation_id": str(invocation.invocation_id), "cell": cell.name},
            )
            content = self._store.read_scoped(
                session, invocation.input_artifact_id, invocation.project_id
            ).content
            user_prompt = assemble_user_prompt(content)
            request = GatewayRequest(
                model=agent.config.model,
                system_prompt=agent.config.system_prompt,
                user_prompt=user_prompt,
                api_key_ref=agent.config.api_key_ref,
                max_tokens=4096,
            )
            meter = cost.InvocationMeter(
                session,
                invocation.project_id,
                invocation.invocation_id,
                cell.name,
                cell_budget=cost.Budget(
                    tokens=cell.config.budget_tokens,
                    cost_usd=cell.config.budget_cost_usd,
                ),
                prices=self._prices,
            )
            agent_budget = cost.Budget(
                tokens=agent.config.budget_tokens,
                cost_usd=agent.config.budget_cost_usd,
            )
            gateway = TimeoutGateway(self._gateway, float(cell.config.timeout_s))
            last_outcome = "gateway_error"
            last_error_code: str | None = None
            first_attempt = attempts.next_attempt_number(session, invocation.invocation_id)
            for offset in range(cell.config.max_attempts):
                attempt_number = first_attempt + offset
                row = attempts.add(
                    session,
                    invocation_id=invocation.invocation_id,
                    project_id=invocation.project_id,
                    cell_name=cell.name,
                    agent_name=agent_name,
                    attempt_number=attempt_number,
                    started_at=_now(),
                )
                try:
                    response = meter.call(gateway, request, agent_name, agent_budget)
                except BudgetExceeded:
                    row.outcome = "budget_exceeded"
                    row.error_code = "budget_exceeded"
                    row.ended_at = _now()
                    session.flush()
                    self._emit(
                        invocation.project_id,
                        "budget.breached",
                        creator,
                        {
                            "invocation_id": str(invocation.invocation_id),
                            "error": "budget_exceeded",
                        },
                    )
                    return ExecutionResult(invocation.invocation_id, None, "budget_exceeded")
                except concurrent.futures.TimeoutError:
                    row.outcome = "timeout"
                    row.error_code = "timeout"
                    row.ended_at = _now()
                    session.flush()
                    last_outcome = "timeout"
                    last_error_code = "timeout"
                    continue
                except Exception as exc:  # noqa: BLE001 - any gateway failure retries
                    row.outcome = "gateway_error"
                    row.error_code = getattr(exc, "code", None) or type(exc).__name__
                    row.error_message = str(exc)
                    row.ended_at = _now()
                    session.flush()
                    last_outcome = "gateway_error"
                    last_error_code = row.error_code
                    continue
                if not check_policy(
                    cell.config.validation_policy,
                    content,
                    response.text,
                    PolicyContext(invocation.project_id, invocation.input_artifact_id),
                ):
                    row.outcome = "validation_error"
                    row.error_code = "validation_error"
                    row.ended_at = _now()
                    session.flush()
                    last_outcome = "validation_error"
                    last_error_code = "validation_error"
                    continue
                row.outcome = "success"
                row.ended_at = _now()
                session.flush()
                artifact_type = artifact_type_override or cell.config.output_contract
                artifact = self._store.register(
                    session,
                    invocation.project_id,
                    type=artifact_type,
                    schema_version=cell.config.output_schema_version,
                    content=response.text.encode("utf-8"),
                    parents=[invocation.input_artifact_id],
                    creator=creator,
                )
                if artifact_type_override is None:
                    self._emit(
                        invocation.project_id,
                        "artifact.admitted",
                        creator,
                        {
                            "invocation_id": str(invocation.invocation_id),
                            "artifact_id": str(artifact.artifact_id),
                        },
                        config_versions={
                            "cell_version": cell.version,
                            "agent_version": agent.version,
                        },
                    )
                return ExecutionResult(invocation.invocation_id, artifact.artifact_id, None)
            _ = last_error_code
            self._emit(
                invocation.project_id,
                "invocation.failed",
                creator,
                {
                    "invocation_id": str(invocation.invocation_id),
                    "error": last_outcome,
                },
            )
            return ExecutionResult(invocation.invocation_id, None, last_outcome)
